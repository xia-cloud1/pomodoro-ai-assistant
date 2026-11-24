# -*- coding: utf-8 -*-
"""正常链路演示：Agent 先查日报、再查时段分布，最后给出结论。

运行（在 agent-lab 目录下）：
    python run_demo.py
"""

import sys
from pathlib import Path

LAB_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(LAB_ROOT))

from src.agent import EfficiencyAgent  # noqa: E402
from src.approval import AutoApprove  # noqa: E402
from src.model_stub import StubModel  # noqa: E402

SCRIPT = [
    {"action": "tool_call", "tool": "query_daily_stat",
     "arguments": {"date": "2026-11-23"}},
    {"action": "tool_call", "tool": "query_hour_distribution", "arguments": {}},
    {"action": "final", "answer": "23 日完成 5 个番茄、150 分钟；近 30 天上午 9-10 点与晚间 20 点最集中，建议把难点任务排在这两个时段。"},
]


def main():
    agent = EfficiencyAgent(StubModel(SCRIPT), AutoApprove(),
                             log_dir=LAB_ROOT / "runs")
    rec = agent.run("看看我最近一天的专注情况和高效时段")

    print("任务编号：", rec["taskId"])
    print("最终状态：", rec["status"])
    print("执行步数：", rec["steps"])
    print("工具调用：", [c["tool"] for c in rec["toolCalls"]])
    print("耗时(ms)：", rec["elapsedMs"])
    print("最终回答：", rec["answer"])
    print("\n执行轨迹：")
    for entry in rec["logs"]:
        print(" -", entry["step"], entry["event"],
              {k: v for k, v in entry.items() if k not in ("step", "event", "at")})


if __name__ == "__main__":
    main()
