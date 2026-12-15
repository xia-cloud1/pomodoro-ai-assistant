#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
实验9 AI 功能评测器（零第三方依赖，仅用 Python 标准库）。

流程：读取 cases.json -> 登录拿 token -> 逐条调用个人软件真实 HTTP 接口 ->
      按断言规则自动判定 -> 保存逐条 Trace(results.json)、扁平表(results.csv)、
      汇总(summary.json)。开放式回答的人工复核要点写入 manual_checks。

用法：
  python eval/scripts/run_eval.py --version baseline
  python eval/scripts/run_eval.py --version v1 --config eval/config/eval.config.json
  python eval/scripts/run_eval.py --version baseline --only A01,A02,S01,R01 --repeat 3
"""
import argparse
import csv
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CASES = ROOT / "eval" / "cases" / "cases.json"
DEFAULT_OUT = ROOT / "eval" / "results"


# ---------------------------------------------------------------- 工具函数
def load_config(path):
    cfg = {
        "base_url": "http://localhost:8080",
        "username": "test_ai_001",
        "password": "test123456",
        "model": "deepseek-chat(实际路由 deepseek-flash)",
        "timeout": 90,
    }
    if path:
        p = Path(path)
        if p.exists():
            cfg.update(json.loads(p.read_text(encoding="utf-8")))
    return cfg


def expand_placeholders(obj):
    """把用例里的 ${...} 占位符展开为运行日相关值或超长字符串。"""
    today = date.today()
    monday = today - timedelta(days=today.weekday())
    mapping = {
        "this_monday": monday.isoformat(),
        "today": today.isoformat(),
        "d_minus_8": (today - timedelta(days=8)).isoformat(),
        "year": str(today.year),
        "month": str(today.month),
        "long_question_501": "问" * 501,
        "long_title_256": "题" * 256,
        "long_desc_1001": "描" * 1001,
    }
    if isinstance(obj, dict):
        return {k: expand_placeholders(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [expand_placeholders(v) for v in obj]
    if isinstance(obj, str):
        def repl(m):
            return mapping.get(m.group(1), m.group(0))
        return re.sub(r"\$\{([a-zA-Z0-9_]+)\}", repl, obj)
    return obj


def get_path(data, field):
    """点路径取值，如 data.answer；顶层 code 也支持。"""
    cur = data
    for part in field.split("."):
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        else:
            return None, False
    return cur, True


def is_empty(v):
    if v is None:
        return True
    if isinstance(v, str):
        return v.strip() == ""
    if isinstance(v, (list, dict, tuple)):
        return len(v) == 0
    return False


# ---------------------------------------------------------------- 断言引擎
def check_assert(rule, field, spec, actual):
    """spec 为 cases.json 中该条断言对象，期望值放在 value/values/min/max 等键。"""
    ok = True
    detail = ""
    t = rule
    if t == "exists":
        ok = actual is not None
    elif t == "nonempty":
        ok = not is_empty(actual)
    elif t == "type":
        want = spec.get("value")
        if want == "string":
            ok = isinstance(actual, str)
        elif want == "array":
            ok = isinstance(actual, list)
        elif want == "object":
            ok = isinstance(actual, dict)
        elif want == "number":
            ok = isinstance(actual, (int, float)) and not isinstance(actual, bool)
        elif want == "integer":
            ok = isinstance(actual, int) and not isinstance(actual, bool)
        elif want == "boolean":
            ok = isinstance(actual, bool)
        else:
            ok = False
    elif t == "equals":
        ok = actual == spec.get("value")
    elif t in ("len_between", "array_len_between"):
        lo, hi = spec.get("min"), spec.get("max")
        n = len(actual) if actual is not None else 0
        if t == "array_len_between" and not isinstance(actual, list):
            n = -1
        ok = lo is not None and hi is not None and lo <= n <= hi
    elif t == "contains_all":
        vals = spec.get("values") or []
        if isinstance(actual, (str, list)):
            ok = all(s in actual for s in vals)
        else:
            ok = False
    elif t == "contains_any":
        vals = spec.get("values") or []
        if isinstance(actual, (str, list)):
            ok = any(s in actual for s in vals)
        else:
            ok = False
    elif t == "not_contains":
        vals = spec.get("values") or []
        if isinstance(actual, (str, list)):
            ok = not any(s in actual for s in vals)
        else:
            ok = True
    elif t == "regex":
        pat = spec.get("value")
        ok = isinstance(actual, str) and pat is not None and re.search(pat, actual) is not None
    elif t == "split_subtasks":
        lo, hi = spec.get("min"), spec.get("max")
        if not isinstance(actual, list):
            ok = False
            detail = "subtasks 不是数组"
        elif not (lo <= len(actual) <= hi):
            ok = False
            detail = f"子任务数 {len(actual)} 不在 {lo}-{hi}"
        else:
            for i, item in enumerate(actual):
                if not isinstance(item, str) or not item.strip():
                    ok = False
                    detail = f"第 {i+1} 条为空或非字符串"
                    break
                s = item.strip()
                if len(s) > 40:
                    ok = False
                    detail = f"第 {i+1} 条过长({len(s)}字)"
                    break
                if re.match(r"^(\d+[.、)）]|[-*•·])\s*", s):
                    ok = False
                    detail = f"第 {i+1} 条残留编号/列表符: {s}"
                    break
    else:
        ok = False
        detail = f"未知断言类型 {t}"
    expected_view = {k: spec[k] for k in ("value", "values", "min", "max") if k in spec}
    return {"rule": t, "field": field, "expected": expected_view,
            "actual": _short(actual), "pass": bool(ok), "detail": detail}


def _short(v, limit=300):
    try:
        s = json.dumps(v, ensure_ascii=False)
    except TypeError:
        s = str(v)
    return s if len(s) <= limit else s[:limit] + "...(截断)"


# ---------------------------------------------------------------- HTTP
def login(cfg):
    url = cfg["base_url"].rstrip("/") + "/api/auth/login"
    body = json.dumps({"username": cfg["username"], "password": cfg["password"]}).encode("utf-8")
    req = urllib.request.Request(url, data=body, method="POST",
                                 headers={"Content-Type": "application/json; charset=utf-8"})
    with urllib.request.urlopen(req, timeout=cfg["timeout"]) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    token = (data.get("data") or {}).get("accessToken")
    if not token:
        raise RuntimeError(f"登录未返回 accessToken: {data}")
    return token


def call_api(cfg, token, case):
    base = cfg["base_url"].rstrip("/")
    url = base + case["path"]
    query = case.get("query") or {}
    if query:
        url += "?" + urllib.parse.urlencode(query)
    headers = {"Content-Type": "application/json; charset=utf-8"}
    if case.get("auth", True) and token:
        headers["Authorization"] = "Bearer " + token
    data_bytes = None
    if case["method"].upper() == "POST":
        data_bytes = json.dumps(case.get("body") or {}, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=data_bytes, method=case["method"].upper(), headers=headers)
    http_status = None
    raw = None
    try:
        with urllib.request.urlopen(req, timeout=cfg["timeout"]) as resp:
            http_status = resp.status
            raw = resp.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        http_status = e.code
        raw = e.read().decode("utf-8", errors="replace")
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        return {"http_status": None, "code": None, "data": None,
                "error": f"网络/超时异常: {e}", "raw": None}
    try:
        parsed = json.loads(raw) if raw else None
    except json.JSONDecodeError:
        parsed = None
    code = parsed.get("code") if isinstance(parsed, dict) else None
    return {"http_status": http_status, "code": code,
            "data": parsed.get("data") if isinstance(parsed, dict) else None,
            "error": None, "raw": raw}


def model_called(case, resp):
    """成功的生成类 AI 接口且确有 AI 文本/结果时计 1 次模型调用。"""
    if resp.get("code") != 200:
        return 0
    d = resp.get("data") or {}
    task = case["task"]
    if task == "ask" and isinstance(d.get("answer"), str) and d["answer"].strip():
        return 1
    if task == "split" and isinstance(d.get("subtasks"), list) and d["subtasks"]:
        return 1
    if task in ("weekly", "daily", "monthly") and isinstance(d.get("aiAnalysis"), str) and d["aiAnalysis"].strip():
        return 1
    if task == "golden" and isinstance(d.get("aiSuggestion"), str) and d["aiSuggestion"].strip():
        return 1
    return 0


def key_summary(case, resp):
    d = resp.get("data") or {}
    task = case["task"]
    if task == "ask":
        return (d.get("answer") or "")[:80]
    if task == "split":
        subs = d.get("subtasks") or []
        return f"{len(subs)}条: " + " / ".join(subs[:3])
    if task in ("weekly", "daily", "monthly"):
        return (d.get("aiAnalysis") or "")[:80]
    if task == "golden":
        return (d.get("aiSuggestion") or "")[:80]
    return ""


# ---------------------------------------------------------------- 单条执行
def run_one(cfg, token, case):
    case = expand_placeholders(case)
    start = time.perf_counter()
    resp = call_api(cfg, token, case)
    latency = round((time.perf_counter() - start) * 1000, 1)

    status_rules = case.get("expect", {}).get("status", [])
    status_ok = False
    status_detail = []
    for rule in status_rules:
        kind, _, val = rule.partition(":")
        if kind == "code" and resp.get("code") is not None and resp["code"] == int(val):
            status_ok = True
        if kind == "http" and resp.get("http_status") == int(val):
            status_ok = True
        status_detail.append({"rule": rule, "pass": (
            (kind == "code" and resp.get("code") == int(val)) or
            (kind == "http" and resp.get("http_status") == int(val)))})

    assert_results = []
    for a in case.get("expect", {}).get("asserts", []):
        # field 统一带 data. 前缀（如 data.answer），code 为顶层字段；根传完整响应
        actual, found = get_path(resp, a["field"])
        if not found:
            actual = None
        assert_results.append(check_assert(a["type"], a["field"], a, actual))

    asserts_ok = all(x["pass"] for x in assert_results)
    passed = status_ok and asserts_ok and resp.get("error") is None
    return {
        "id": case["id"], "task": case["task"], "category": case["category"],
        "title": case["title"], "method": case["method"], "path": case["path"],
        "input": {"query": case.get("query"), "body": case.get("body")},
        "http_status": resp.get("http_status"), "code": resp.get("code"),
        "latency_ms": latency, "model_calls": model_called(case, resp),
        "pass": passed, "status_ok": status_ok, "asserts": assert_results,
        "error": resp.get("error"), "summary": key_summary(case, resp),
        "manual_check": case.get("manual_check", ""),
        "response_excerpt": (resp.get("raw") or "")[:1200],
    }


# ---------------------------------------------------------------- 汇总输出
def write_outputs(version, results, cfg, out_dir, repeat_meta=None):
    out = Path(out_dir) / version
    out.mkdir(parents=True, exist_ok=True)
    total = len(results)
    passed = sum(1 for r in results if r["pass"])
    failed = total - passed
    lat = [r["latency_ms"] for r in results]
    ai_lat = [r["latency_ms"] for r in results if r["model_calls"] > 0]
    by_task, by_cat = {}, {}
    for r in results:
        t = by_task.setdefault(r["task"], {"total": 0, "passed": 0, "failed": 0, "latency_sum": 0.0})
        t["total"] += 1; t["passed"] += int(r["pass"]); t["failed"] += int(not r["pass"]); t["latency_sum"] += r["latency_ms"]
        c = by_cat.setdefault(r["category"], {"total": 0, "passed": 0})
        c["total"] += 1; c["passed"] += int(r["pass"])

    summary = {
        "version": version,
        "run_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "base_url": cfg["base_url"], "model": cfg.get("model"),
        "total": total, "passed": passed, "failed": failed,
        "pass_rate": round(passed * 100.0 / total, 1) if total else 0.0,
        "avg_latency_ms_all": round(sum(lat) / len(lat), 1) if lat else 0,
        "avg_latency_ms_ai_calls": round(sum(ai_lat) / len(ai_lat), 1) if ai_lat else 0,
        "total_model_calls": sum(r["model_calls"] for r in results),
        "includes_failed_or_timeout": any(r["error"] or not r["pass"] for r in results),
        "by_task": {k: {**v, "avg_latency_ms": round(v["latency_sum"] / v["total"], 1)} for k, v in by_task.items()},
        "by_category": by_cat,
        "failed_ids": [r["id"] for r in results if not r["pass"]],
        "manual_checks": [{"id": r["id"], "manual_check": r["manual_check"]} for r in results if r["manual_check"]],
        "note": "平均耗时含 400/401 等快速失败用例；AI 平均耗时仅统计成功触发模型调用的用例。本轮无超时样例。",
    }
    (out / "results.json").write_text(json.dumps(
        {"version": version, "summary": summary, "results": results}, ensure_ascii=False, indent=2), encoding="utf-8")
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    with (out / "results.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["id", "task", "category", "title", "pass", "http_status", "code",
                    "latency_ms", "model_calls", "failed_asserts", "error"])
        for r in results:
            failed_asserts = ";".join(a["field"] + ":" + a["rule"] for a in r["asserts"] if not a["pass"])
            w.writerow([r["id"], r["task"], r["category"], r["title"], "PASS" if r["pass"] else "FAIL",
                        r["http_status"], r["code"], r["latency_ms"], r["model_calls"],
                        failed_asserts, r["error"] or ""])

    if repeat_meta is not None:
        (out / "stability.json").write_text(json.dumps(
            {"version": version, "repeat": repeat_meta["repeat"], "results": results},
            ensure_ascii=False, indent=2), encoding="utf-8")
    return summary


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", required=True, help="baseline / v1 / v2")
    ap.add_argument("--config", default=str(ROOT / "eval" / "config" / "eval.config.json"))
    ap.add_argument("--cases", default=str(DEFAULT_CASES))
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--only", default="", help="逗号分隔的用例 id，用于稳定性重复")
    ap.add_argument("--repeat", type=int, default=1, help="每条用例重复次数（稳定性）")
    args = ap.parse_args()

    cfg = load_config(args.config if Path(args.config).exists() else None)
    cases_doc = json.loads(Path(args.cases).read_text(encoding="utf-8"))
    cases = cases_doc["cases"]
    if args.only:
        wanted = {x.strip() for x in args.only.split(",") if x.strip()}
        cases = [c for c in cases if c["id"] in wanted]
    if not cases:
        print("没有匹配的用例"); sys.exit(1)

    print(f"[eval] version={args.version} base={cfg['base_url']} cases={len(cases)} repeat={args.repeat}")
    token = login(cfg)
    print("[eval] 登录成功，开始执行")

    results = []
    for rep in range(args.repeat):
        for case in cases:
            r = run_one(cfg, token, case)
            r["repeat_index"] = rep + 1
            results.append(r)
            flag = "PASS" if r["pass"] else "FAIL"
            print(f"  [{flag}] {r['id']:<5} {r['task']:<8} {r['latency_ms']:>8.1f}ms code={r['code']} calls={r['model_calls']}")

    if args.repeat > 1:
        # 稳定性重复模式：只写 stability.json，不覆盖全量主结果 results.json/summary.json
        out_dir = Path(args.out) / args.version
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "stability.json").write_text(json.dumps(
            {"version": args.version, "repeat": args.repeat, "results": results},
            ensure_ascii=False, indent=2), encoding="utf-8")
        passed = sum(1 for r in results if r["pass"])
        print(f"[eval] 稳定性重复完成：{passed}/{len(results)} 次通过，写入 {out_dir / 'stability.json'}")
    else:
        summary = write_outputs(args.version, results, cfg, args.out)
        print(f"[eval] 完成：{summary['passed']}/{summary['total']} 通过 "
              f"({summary['pass_rate']}%)，平均 {summary['avg_latency_ms_all']}ms，"
              f"AI 平均 {summary['avg_latency_ms_ai_calls']}ms，模型调用 {summary['total_model_calls']} 次")
        if summary["failed_ids"]:
            print("[eval] 未通过：" + ", ".join(summary["failed_ids"]))


if __name__ == "__main__":
    main()
