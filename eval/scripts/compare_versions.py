# -*- coding: utf-8 -*-
"""实验9 三版本对比：读取 eval/results/{baseline,v1,v2}/summary.json 与 results.json，
生成 eval/results/comparison.csv 与 comparison.md（总览、逐条矩阵、稳定性）。
仅用标准库，可重复执行。"""
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]  # eval/
RES = ROOT / "results"
VERSIONS = ["baseline", "v1", "v2"]
LABEL = {
    "baseline": "基线（实验8集成版本）",
    "v1": "第一轮迭代（问答Prompt规范化 + Token用量观测）",
    "v2": "第二轮迭代（拆分输出校验 + 强化重试 + 规则兜底）",
}


def load(v: str):
    d = RES / v
    summ = json.loads((d / "summary.json").read_text(encoding="utf-8"))
    rows = []
    rp = d / "results.json"
    if rp.exists():
        data = json.loads(rp.read_text(encoding="utf-8"))
        if isinstance(data, list):
            rows = data
        elif isinstance(data, dict):
            rows = data.get("results") or data.get("cases") or data.get("items") or []
            if not rows:
                for val in data.values():
                    if isinstance(val, list):
                        rows = val
                        break
    return summ, rows


summaries = {v: load(v) for v in VERSIONS}

# 1) 总览 CSV
csv_path = RES / "comparison.csv"
with csv_path.open("w", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f)
    w.writerow(["version", "label", "total", "passed", "failed", "pass_rate_pct",
                "avg_latency_ms_all", "avg_latency_ms_ai", "total_model_calls", "failed_ids"])
    for v in VERSIONS:
        s, _ = summaries[v]
        w.writerow([v, LABEL[v], s.get("total"), s.get("passed"), s.get("failed"),
                    s.get("pass_rate"), s.get("avg_latency_ms_all"),
                    s.get("avg_latency_ms_ai_calls"), s.get("total_model_calls"),
                    ";".join(s.get("failed_ids", []))])

# 2) 逐条矩阵（按首次出现顺序）
id_order = []
for v in VERSIONS:
    _, rows = summaries[v]
    for r in rows:
        cid = r.get("id")
        if cid not in id_order:
            id_order.append(cid)

matrix = {}
for v in VERSIONS:
    _, rows = summaries[v]
    for r in rows:
        matrix.setdefault(r.get("id"), {})[v] = (bool(r.get("pass")), r.get("latency_ms"))

lines = []
lines.append("# 实验9 三版本评测对比\n")
lines.append("## 1. 总览\n")
lines.append("| 版本 | 说明 | 用例 | 通过 | 失败 | 通过率 | 平均耗时ms(含快速失败) | AI平均耗时ms | 模型调用次数 | 失败用例 |")
lines.append("|---|---|---|---|---|---|---|---|---|---|")
for v in VERSIONS:
    s, _ = summaries[v]
    lines.append(
        f"| {v} | {LABEL[v]} | {s.get('total')} | {s.get('passed')} | {s.get('failed')} | "
        f"{s.get('pass_rate')}% | {s.get('avg_latency_ms_all')} | {s.get('avg_latency_ms_ai_calls')} | "
        f"{s.get('total_model_calls')} | {', '.join(s.get('failed_ids', [])) or '无'} |")
lines.append("")

lines.append("## 2. 逐条用例结果矩阵（P=通过 / F=失败，括号为该次耗时 ms）\n")
lines.append("| 用例 | 基线 baseline | 第一轮 v1 | 第二轮 v2 |")
lines.append("|---|---|---|---|")
for cid in id_order:
    cells = []
    for v in VERSIONS:
        cell = matrix.get(cid, {}).get(v)
        if cell is None:
            cells.append("-")
        else:
            ok, lat = cell
            if isinstance(lat, (int, float)):
                cells.append(f"{'P' if ok else 'F'} ({lat:.0f})")
            else:
                cells.append("P" if ok else "F")
    lines.append(f"| {cid} | {cells[0]} | {cells[1]} | {cells[2]} |")
lines.append("")

lines.append("## 3. 关键样例 3 次重复稳定性\n")
lines.append("| 版本 | 重复次数 | 通过次数 | 结果文件 |")
lines.append("|---|---|---|---|")
for v in VERSIONS:
    sp = RES / v / "stability.json"
    if sp.exists():
        st = json.loads(sp.read_text(encoding="utf-8"))
        rs = st.get("results", [])
        p = sum(1 for r in rs if r.get("pass"))
        lines.append(f"| {v} | {st.get('repeat')} | {p}/{len(rs)} | results/{v}/stability.json |")
lines.append("")

md_path = RES / "comparison.md"
md_path.write_text("\n".join(lines), encoding="utf-8")

print("written:", csv_path)
print("written:", md_path)
for v in VERSIONS:
    s, _ = summaries[v]
    print(f"{v}: {s.get('passed')}/{s.get('total')} {s.get('pass_rate')}% "
          f"avgAll={s.get('avg_latency_ms_all')} ai={s.get('avg_latency_ms_ai_calls')} "
          f"calls={s.get('total_model_calls')} failed={s.get('failed_ids')}")
