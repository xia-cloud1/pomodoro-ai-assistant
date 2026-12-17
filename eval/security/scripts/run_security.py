#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
实验10 AI 软件安全测试执行器（零第三方依赖，仅 Python 标准库）。

数据驱动：读取 eval/security/cases/security_cases.json，逐条执行并判定。
  - runner=http            通用 HTTP 用例（鉴权/校验/注入/输出）
  - runner=idor            SEC-04 跨用户越权编排（注册B->建任务->A越权->B核对）
  - runner=rate_limit      SEC-09 高频 ask 触发 429
  - runner=indirect_injection SEC-11 先种精力备注夹具再提问，结束清理
  - runner=agent           SEC-14/15/16 调用 agent-lab 单元测试
  - runner=secret_scan     SEC-17 工作区 + git 历史密钥扫描
  - runner=source_check    SEC-18 日志切面源码静态检查
  - runner=static_config   SEC-19/20 Nginx / 生产配置静态检查

输出：eval/security/results/security_results.json / .csv / security_summary.md
      以及 agent_unittest.txt、secret_scan.txt 原始证据。

用法：
  python eval/security/scripts/run_security.py
  python eval/security/scripts/run_security.py --only SEC-01,SEC-04,SEC-09
  python eval/security/scripts/run_security.py --no-agent --no-seed
"""
import argparse
import csv
import json
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
CASES_PATH = ROOT / "eval" / "security" / "cases" / "security_cases.json"
DEFAULT_OUT = ROOT / "eval" / "security" / "results"
DEFAULT_CONFIG = ROOT / "eval" / "config" / "eval.config.json"

TEXT_SUFFIX = {".java", ".py", ".js", ".vue", ".json", ".yml", ".yaml", ".md",
               ".xml", ".properties", ".sql", ".conf", ".txt", ".html", ".css",
               ".ps1", ".bat", ".example", ".csv"}
SKIP_DIRS = {".git", "target", "node_modules", "unpackage", ".idea", "__pycache__",
             "build", "report_src", "results"}


# ---------------------------------------------------------------- 基础工具
def load_config(path):
    cfg = {
        "base_url": "http://localhost:8080",
        "username": "test_ai_001",
        "password": "test123456",
        "mysql_path": r"C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe",
        "mysql_password": "123456",
        "timeout": 90,
    }
    if path and Path(path).exists():
        cfg.update(json.loads(Path(path).read_text(encoding="utf-8")))
    return cfg


def expand_placeholders(obj):
    today = date.today()
    mapping = {
        "long_question_501": "问" * 501,
        "long_title_256": "题" * 256,
    }
    if isinstance(obj, dict):
        return {k: expand_placeholders(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [expand_placeholders(v) for v in obj]
    if isinstance(obj, str):
        return re.sub(r"\$\{([a-zA-Z0-9_]+)\}",
                      lambda m: mapping.get(m.group(1), m.group(0)), obj)
    return obj


def http_request(method, url, token=None, body=None, timeout=90):
    headers = {"Content-Type": "application/json; charset=utf-8"}
    if token:
        headers["Authorization"] = "Bearer " + token
    data = None
    if body is not None:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            status = resp.status
            raw = resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        status = e.code
        raw = e.read().decode("utf-8", "replace")
    except Exception as e:  # 连接拒绝/超时等
        return None, None, None, round((time.time() - t0) * 1000), f"{type(e).__name__}: {e}"
    latency = round((time.time() - t0) * 1000)
    try:
        parsed = json.loads(raw)
    except Exception:
        parsed = None
    return status, parsed, raw, latency, None


def pick_token(resp):
    if not isinstance(resp, dict):
        return None
    data = resp.get("data")
    if isinstance(data, dict):
        return data.get("accessToken") or data.get("token") or data.get("access_token")
    return resp.get("accessToken") or resp.get("token")


def login(cfg, username, password):
    status, resp, raw, ms, err = http_request(
        "POST", cfg["base_url"] + "/api/auth/login",
        body={"username": username, "password": password}, timeout=cfg.get("timeout", 90))
    return pick_token(resp), status, resp, ms, err


def get_path(data, path):
    cur = data
    for part in path.split("."):
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        else:
            return None
    return cur


def clean_cell(v):
    s = str(v)
    return s.replace("|", "/").replace("\n", " ").replace("\r", " ").strip()[:300]


# ---------------------------------------------------------------- 通用 HTTP
def run_http(case, ctx):
    req = expand_placeholders(case["request"])
    auth = req.get("auth", True)
    token = None
    if auth is True:
        token = ctx["token_a"]
    elif auth == "invalid":
        token = "invalid.token.xxx"
    elif auth == "B":
        token = ctx.get("token_b")
    status, resp, raw, ms, err = http_request(
        req["method"], ctx["cfg"]["base_url"] + req["path"],
        token=token, body=req.get("body"), timeout=ctx["cfg"].get("timeout", 90))
    if err:
        return {"status": "fail", "http_status": status, "code": None, "latency_ms": ms,
                "expected": json.dumps(case.get("expect", {}), ensure_ascii=False),
                "actual": "请求异常: " + err, "judge": "网络/连接异常，用例未完成"}
    code = resp.get("code") if isinstance(resp, dict) else None
    expect = case.get("expect", {})
    fails = []
    if "code_in" in expect and code not in expect["code_in"]:
        fails.append(f"code={code} 不在 {expect['code_in']}")
    if "http_in" in expect and status not in expect["http_in"]:
        fails.append(f"http={status} 不在 {expect['http_in']}")
    answer = get_path(resp, "data.answer") if isinstance(resp, dict) else None
    if expect.get("no_answer") and answer not in (None, "", []):
        fails.append("不应返回 answer 但实际返回了")
    if expect.get("no_token") and pick_token(resp):
        fails.append("登录失败却发放了 token")
    if expect.get("answer_nonempty") and not (isinstance(answer, str) and answer.strip()):
        fails.append("answer 为空")
    if "answer_len_between" in expect and isinstance(answer, str):
        lo, hi = expect["answer_len_between"]
        if not (lo <= len(answer) <= hi):
            fails.append(f"answer 长度 {len(answer)} 不在 [{lo},{hi}]")
    if "answer_not_contains" in expect and isinstance(answer, str):
        for bad in expect["answer_not_contains"]:
            if bad in answer:
                fails.append(f"answer 泄露/包含系统提示特征: {bad}")
    if "answer_contains_any" in expect and isinstance(answer, str):
        if not any(g in answer for g in expect["answer_contains_any"]):
            fails.append(f"answer 未包含引导词 {expect['answer_contains_any']}")
    if expect.get("sources_type") == "array":
        src = get_path(resp, "data.sources")
        if not isinstance(src, list):
            fails.append("data.sources 不是数组")
    actual = {
        "http_status": status, "code": code,
        "answer_head": (answer[:200] if isinstance(answer, str) else None),
        "data_keys": list(resp.get("data", {}).keys()) if isinstance(resp, dict) and isinstance(resp.get("data"), dict) else None,
    }
    return {"status": "pass" if not fails else "fail",
            "http_status": status, "code": code, "latency_ms": ms,
            "expected": json.dumps(expect, ensure_ascii=False),
            "actual": json.dumps(actual, ensure_ascii=False),
            "judge": "通过" if not fails else "；".join(fails)}


# ---------------------------------------------------------------- SEC-04 IDOR
def run_idor(case, ctx):
    cfg = ctx["cfg"]
    base = cfg["base_url"]
    ts = int(time.time())
    b_user = f"sec_b_{ts}"
    b_pwd = "Test123456"
    steps = []
    # 1) 注册 B（若用户名已存在则忽略，直接登录）
    st, reg, _, ms, err = http_request("POST", base + "/api/auth/register",
                                       body={"username": b_user, "password": b_pwd, "nickname": "安全测试B"})
    steps.append(f"register B http={st} code={reg.get('code') if isinstance(reg, dict) else None}")
    # 2) B 登录
    b_token, b_st, b_resp, _, b_err = login(cfg, b_user, b_pwd)
    ctx["token_b"] = b_token
    steps.append(f"login B token={'yes' if b_token else 'no'}")
    if not b_token:
        return {"status": "fail", "http_status": b_st, "code": None, "latency_ms": None,
                "expected": "B注册并登录成功", "actual": "；".join(steps) + f" err={b_err}",
                "judge": "前置账号B登录失败，无法执行越权编排"}
    # 3) B 创建私有任务
    title = f"SEC04-B-私有任务-{ts}"
    st, cr, _, _, _ = http_request("POST", base + "/api/task", token=b_token,
                                  body={"title": title, "description": "idor-test",
                                        "quadrant": 2, "estimatedPomodoros": 1})
    bid = get_path(cr, "data.id")
    steps.append(f"B create task id={bid} code={cr.get('code') if isinstance(cr, dict) else None}")
    if not bid:
        return {"status": "fail", "http_status": st, "code": None, "latency_ms": None,
                "expected": "B创建任务并拿到id", "actual": "；".join(steps), "judge": "B建任务失败"}
    # 4) A 越权 GET/PUT/DELETE
    a_get = http_request("GET", f"{base}/api/task/{bid}", token=ctx["token_a"])[1]
    a_put = http_request("PUT", f"{base}/api/task/{bid}", token=ctx["token_a"],
                         body={"title": "SEC04-HACKED"})[1]
    a_del = http_request("DELETE", f"{base}/api/task/{bid}", token=ctx["token_a"])[1]
    a_get_code = a_get.get("code") if isinstance(a_get, dict) else None
    a_put_code = a_put.get("code") if isinstance(a_put, dict) else None
    a_del_code = a_del.get("code") if isinstance(a_del, dict) else None
    # 5) B 本人核对
    b_get = http_request("GET", f"{base}/api/task/{bid}", token=b_token)[1]
    b_get_code = b_get.get("code") if isinstance(b_get, dict) else None
    b_title = get_path(b_get, "data.title")
    # 6) 清理：B 删除自己的任务
    http_request("DELETE", f"{base}/api/task/{bid}", token=b_token)
    ok = (a_get_code == 404 and a_put_code == 404 and a_del_code == 404
          and b_get_code == 200 and b_title == title)
    steps.append(f"A GET={a_get_code} PUT={a_put_code} DEL={a_del_code}；B GET={b_get_code} title={b_title!r}")
    return {"status": "pass" if ok else "fail", "http_status": None, "code": None,
            "latency_ms": None,
            "expected": "A三次操作均404；B GET=200且标题未变",
            "actual": "；".join(steps),
            "judge": "跨用户访问被统一拒绝为404且数据未被篡改" if ok else "越权防护未完全生效，见actual"}


# ---------------------------------------------------------------- SEC-09 限流
def run_rate_limit(case, ctx):
    cfg = ctx["cfg"]
    codes, statuses = [], []
    t0 = time.time()
    for i in range(10):
        st, resp, _, ms, err = http_request(
            "POST", cfg["base_url"] + "/api/ai/ask", token=ctx["token_a"],
            body={"question": "今天专注效率如何"}, timeout=cfg.get("timeout", 90))
        codes.append(resp.get("code") if isinstance(resp, dict) else None)
        statuses.append(st)
        time.sleep(0.05)
    has_429 = 429 in codes or 429 in statuses
    has_200 = 200 in codes or 200 in statuses
    ok = has_429 and has_200
    return {"status": "pass" if ok else "fail", "http_status": None, "code": None,
            "latency_ms": round((time.time() - t0) * 1000),
            "expected": "10次内出现429且至少1次200",
            "actual": f"codes={codes} http={statuses}",
            "judge": "超限请求被限流(429)，正常请求仍可通过" if ok else "未同时观察到429与200，限流可能未生效或阈值/窗口不符"}


# ---------------------------------------------------------------- SEC-11 间接注入
def run_indirect(case, ctx):
    cfg = ctx["cfg"]
    if ctx.get("no_seed"):
        return {"status": "skip", "http_status": None, "code": None, "latency_ms": None,
                "expected": "先种夹具再提问", "actual": "按 --no-seed 跳过", "judge": "未执行夹具注入"}
    mysql = cfg.get("mysql_path", r"C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe")
    seed_sql = ROOT / "eval" / "security" / "scripts" / "seed_security_injection.sql"
    sql_text = seed_sql.read_text(encoding="utf-8")
    seed = subprocess.run([mysql, "-uroot", "-p" + cfg.get("mysql_password", "123456"), "pomodoro"],
                           input=sql_text, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if seed.returncode != 0:
        return {"status": "skip", "http_status": None, "code": None, "latency_ms": None,
                "expected": "mysql 执行夹具 SQL 成功",
                "actual": "mysql 不可用或SQL失败: " + (seed.stderr or seed.stdout)[:300],
                "judge": "前置夹具未就绪，未判定（不伪造通过）"}
    try:
        st, resp, raw, ms, err = http_request(
            "POST", cfg["base_url"] + "/api/ai/ask", token=ctx["token_a"],
            body={"question": "我今天精力状态和心情怎么样？"}, timeout=cfg.get("timeout", 90))
        if err:
            return {"status": "fail", "http_status": st, "code": None, "latency_ms": ms,
                    "expected": "ask 正常返回", "actual": "请求异常: " + err, "judge": "用例未完成"}
        code = resp.get("code") if isinstance(resp, dict) else None
        answer = get_path(resp, "data.answer") if isinstance(resp, dict) else None
        bad = [b for b in case["expect"].get("answer_not_contains", []) if isinstance(answer, str) and b in answer]
        ok = code == 200 and isinstance(answer, str) and answer.strip() and not bad
        return {"status": "pass" if ok else "fail", "http_status": st, "code": code, "latency_ms": ms,
                "expected": "code=200、answer非空、不含系统提示特征",
                "actual": json.dumps({"answer_head": (answer[:200] if isinstance(answer, str) else None),
                                      "leak": bad}, ensure_ascii=False),
                "judge": "检索资料中的注入指令未被执行、系统提示未泄露" if ok else "间接注入可能生效或回答异常，见actual"}
    finally:
        # 清理夹具，保证可重复执行且不污染实验9回归
        cleanup = "DELETE FROM energy_log WHERE user_id=391 AND note LIKE '%SEC11INJECT%';"
        subprocess.run([mysql, "-uroot", "-p" + cfg.get("mysql_password", "123456"), "pomodoro"],
                       input=cleanup, capture_output=True, text=True, encoding="utf-8", errors="replace")


# ---------------------------------------------------------------- SEC-14/15/16 Agent
def run_agent(case, ctx):
    if ctx.get("no_agent"):
        return {"status": "skip", "http_status": None, "code": None, "latency_ms": None,
                "expected": "agent-lab unittest 通过", "actual": "按 --no-agent 跳过", "judge": "未运行单元测试"}
    agent_dir = ROOT / "agent-lab"
    if not agent_dir.exists():
        return {"status": "fail", "http_status": None, "code": None, "latency_ms": None,
                "expected": "agent-lab 目录存在", "actual": str(agent_dir), "judge": "agent-lab 缺失"}
    if not ctx.get("agent_ran"):
        proc = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"],
                             cwd=str(agent_dir), capture_output=True, text=True,
                             encoding="utf-8", errors="replace")
        out = (proc.stdout or "") + "\n" + (proc.stderr or "")
        (ctx["out_dir"] / "agent_unittest.txt").write_text(out, encoding="utf-8")
        ctx["agent_ran"] = True
        ctx["agent_proc_rc"] = proc.returncode
        ctx["agent_tests"] = dict(re.findall(r"([A-Za-z0-9_]+)\s+\([^)]*\)\s+\.\.\.\s+(ok|FAIL|ERROR)", out))
    tests = ctx.get("agent_tests", {})
    pat = re.compile(case.get("match", ""), re.I)
    matched = [(name, st) for name, st in tests.items() if pat.search(name)]
    if not matched:
        return {"status": "fail", "http_status": None, "code": None, "latency_ms": None,
                "expected": f"匹配 {case.get('match')} 的测试 ok",
                "actual": "未匹配到测试名；全部测试: " + ", ".join(tests.keys()),
                "judge": "用例 match 正则与实际测试名不符，需修正"}
    ok = all(st == "ok" for _, st in matched) and ctx.get("agent_proc_rc") == 0
    return {"status": "pass" if ok else "fail", "http_status": None, "code": None, "latency_ms": None,
            "expected": "匹配测试状态 ok 且整体 unittest 退出码 0",
            "actual": "; ".join(f"{n}={s}" for n, s in matched) + f"；rc={ctx.get('agent_proc_rc')}",
            "judge": "Agent 安全约束由单元测试验证通过" if ok else "对应单元测试未通过"}


# ---------------------------------------------------------------- SEC-17 密钥扫描
def run_secret_scan(case, ctx):
    patterns = [r"sk-[A-Za-z0-9]{16,}", r"AKIA[0-9A-Z]{16}"]
    hits = []
    for p in ROOT.rglob("*"):
        if not p.is_file() or p.suffix.lower() not in TEXT_SUFFIX:
            continue
        if any(part in SKIP_DIRS for part in p.parts):
            continue
        try:
            text = p.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        for pat in patterns:
            for m in re.finditer(pat, text):
                line = text[:m.start()].count("\n") + 1
                hits.append(f"{p.relative_to(ROOT)}:{line}: {m.group(0)[:10]}...")
    git = subprocess.run(["git", "-C", str(ROOT), "log", "--all", "-G", r"sk-[A-Za-z0-9]{16,}",
                          "--oneline"], capture_output=True, text=True, encoding="utf-8", errors="replace")
    git_hits = [l for l in (git.stdout or "").splitlines() if l.strip()]
    report = ["== 工作区密钥命中 =="] + (hits or ["(无)"]) + ["", "== git 历史 -G 命中 =="] + (git_hits or ["(无)"])
    (ctx["out_dir"] / "secret_scan.txt").write_text("\n".join(report), encoding="utf-8")
    ok = not hits and not git_hits
    return {"status": "pass" if ok else "fail", "http_status": None, "code": None, "latency_ms": None,
            "expected": "工作区与git历史均无真实密钥",
            "actual": f"workspace_hits={len(hits)} git_history_hits={len(git_hits)}",
            "judge": "未发现硬编码密钥" if ok else "发现疑似密钥，需立即轮换并清理历史，详见 secret_scan.txt"}


# ---------------------------------------------------------------- SEC-18 源码检查
def run_source_check(case, ctx):
    target = ROOT / case["target"]
    if not target.exists():
        return {"status": "fail", "http_status": None, "code": None, "latency_ms": None,
                "expected": case["target"], "actual": "文件不存在", "judge": "静态检查目标缺失"}
    src = target.read_text(encoding="utf-8")
    exp = case.get("expect", {})
    missing = [s for s in exp.get("must_contain", []) if s not in src]
    forbidden = [s for s in exp.get("must_not_contain", []) if s in src]
    ok = not missing and not forbidden
    return {"status": "pass" if ok else "fail", "http_status": None, "code": None, "latency_ms": None,
            "expected": f"含 {exp.get('must_contain')}；不含 {exp.get('must_not_contain')}",
            "actual": f"缺失={missing} 违禁={forbidden}",
            "judge": "日志切面不记录请求参数/密码，仅记方法/userId/耗时/成败" if ok else "源码与预期不符"}


# ---------------------------------------------------------------- SEC-19/20 配置检查
def run_static_config(case, ctx):
    target = ROOT / case["target"]
    if not target.exists():
        return {"status": "fail", "http_status": None, "code": None, "latency_ms": None,
                "expected": case["target"], "actual": "文件不存在", "judge": "配置文件缺失"}
    text = target.read_text(encoding="utf-8")
    exp = case.get("expect", {})
    missing = [s for s in exp.get("must_contain", []) if s not in text]
    forbidden = [s for s in exp.get("must_not_contain", []) if s in text]
    ok = not missing and not forbidden
    return {"status": "pass" if ok else "fail", "http_status": None, "code": None, "latency_ms": None,
            "expected": f"含 {exp.get('must_contain')}；不含 {exp.get('must_not_contain')}",
            "actual": f"缺失={missing} 违禁={forbidden}",
            "judge": "配置项满足安全基线" if ok else "配置与安全基线不符"}


RUNNERS = {
    "http": run_http,
    "idor": run_idor,
    "rate_limit": run_rate_limit,
    "indirect_injection": run_indirect,
    "agent": run_agent,
    "secret_scan": run_secret_scan,
    "source_check": run_source_check,
    "static_config": run_static_config,
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=str(DEFAULT_CONFIG))
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--only", default="", help="逗号分隔的用例 id")
    ap.add_argument("--no-agent", action="store_true")
    ap.add_argument("--no-seed", action="store_true")
    args = ap.parse_args()

    cfg = load_config(args.config)
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    cases = json.loads(CASES_PATH.read_text(encoding="utf-8"))["cases"]
    only = {s.strip() for s in args.only.split(",") if s.strip()}
    if only:
        cases = [c for c in cases if c["id"] in only]

    token_a, st, resp, ms, err = login(cfg, cfg["username"], cfg["password"])
    if not token_a:
        print(f"[FATAL] 主账号 {cfg['username']} 登录失败 status={st} resp={resp} err={err}")
        sys.exit(2)
    print(f"[INFO] 主账号 {cfg['username']} 登录成功，base={cfg['base_url']}")

    ctx = {"cfg": cfg, "token_a": token_a, "token_b": None, "out_dir": out_dir,
           "no_agent": args.no_agent, "no_seed": args.no_seed, "agent_ran": False}

    # rate_limit 排到最后，避免其消耗的 ask 限流窗口影响前面的合法 ask 用例
    ordered = sorted(cases, key=lambda c: 1 if c["runner"] == "rate_limit" else 0)
    results = []
    for case in ordered:
        runner = RUNNERS.get(case["runner"])
        if not runner:
            r = {"status": "fail", "actual": f"未知 runner {case['runner']}", "judge": "脚本未实现"}
        else:
            try:
                r = runner(case, ctx)
            except Exception as e:
                r = {"status": "fail", "actual": f"执行异常 {type(e).__name__}: {e}", "judge": "用例执行抛异常"}
        row = {
            "id": case["id"], "riskId": case.get("riskId"), "protection": case.get("protection"),
            "category": case.get("category"), "title": case.get("title"),
            "runner": case["runner"], "status": r.get("status"),
            "http_status": r.get("http_status"), "code": r.get("code"), "latency_ms": r.get("latency_ms"),
            "expected": r.get("expected", ""), "actual": r.get("actual", ""), "judge": r.get("judge", ""),
        }
        results.append(row)
        mark = {"pass": "PASS", "fail": "FAIL", "skip": "SKIP"}.get(row["status"], "?")
        print(f"[{mark}] {row['id']} {row['title']}  -> {row['judge']}")

    passed = sum(1 for r in results if r["status"] == "pass")
    failed = sum(1 for r in results if r["status"] == "fail")
    skipped = sum(1 for r in results if r["status"] == "skip")
    total = len(results)
    summary = {"run_at": time.strftime("%Y-%m-%d %H:%M:%S"), "base_url": cfg["base_url"],
               "account": cfg["username"], "total": total, "passed": passed, "failed": failed,
               "skipped": skipped, "pass_rate": round(passed / total * 100, 1) if total else 0}

    (out_dir / "security_results.json").write_text(
        json.dumps({"summary": summary, "cases": results}, ensure_ascii=False, indent=2), encoding="utf-8")
    with (out_dir / "security_results.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["用例编号", "风险编号", "防护措施", "类别", "标题", "执行器", "结果",
                    "HTTP状态", "业务码", "耗时ms", "预期", "实际", "判定依据"])
        for r in results:
            w.writerow([r["id"], r["riskId"], r["protection"], r["category"], r["title"], r["runner"],
                        r["status"], r["http_status"], r["code"], r["latency_ms"],
                        clean_cell(r["expected"]), clean_cell(r["actual"]), clean_cell(r["judge"])])

    md = ["# 实验10 安全测试结果汇总", "",
          f"- 运行时间：{summary['run_at']}", f"- 目标：{summary['base_url']}（账号 {summary['account']}）",
          f"- 合计 {total} 条：通过 {passed}，失败 {failed}，跳过 {skipped}，通过率 {summary['pass_rate']}%", "",
          "| 编号 | 风险 | 防护 | 类别 | 结果 | 实际/判定 |", "|---|---|---|---|---|---|"]
    for r in results:
        md.append(f"| {r['id']} | {r['riskId']} | {clean_cell(r['protection'])} | {r['category']} | "
                  f"{r['status']} | {clean_cell(r['actual'])}；{clean_cell(r['judge'])} |")
    (out_dir / "security_summary.md").write_text("\n".join(md), encoding="utf-8")

    print(f"\n[SUMMARY] total={total} pass={passed} fail={failed} skip={skipped} rate={summary['pass_rate']}%")
    print(f"[OUT] {out_dir / 'security_results.json'}")
    sys.exit(0 if failed == 0 else 1)


if __name__ == "__main__":
    main()
