# -*- coding: utf-8 -*-
"""实验六测试：覆盖正常完成、参数错误、工具异常、步数/时间上限、人工确认（同意与拒绝）。

运行方式（在 agent-lab 目录下）：
    python -m unittest discover -s tests -v
"""

import json
import os
import sys
import unittest
from pathlib import Path

LAB_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB_ROOT))

from src import tools, registry  # noqa: E402
from src.agent import EfficiencyAgent  # noqa: E402
from src.approval import AutoApprove, AutoReject  # noqa: E402
from src.harness import RunStatus  # noqa: E402
from src.model_stub import StubModel  # noqa: E402

DATA_FILE = LAB_ROOT / "data" / "sample_stats.json"
RUN_DIR = LAB_ROOT / "runs"


def _load():
    with open(DATA_FILE, encoding="utf-8") as f:
        return json.load(f)


class AgentHarnessTest(unittest.TestCase):
    def setUp(self):
        # 备份样例数据，避免写工具测试污染基准数据
        self._backup = _load()

    def tearDown(self):
        with open(DATA_FILE, "w", encoding="utf-8") as f:
            json.dump(self._backup, f, ensure_ascii=False, indent=2)

    # 1. 正常完成：两次只读工具后给出最终结论
    def test_normal_completion(self):
        script = [
            {"action": "tool_call", "tool": "query_daily_stat",
             "arguments": {"date": "2026-11-23"}},
            {"action": "tool_call", "tool": "query_hour_distribution", "arguments": {}},
            {"action": "final", "answer": "23 日完成 5 个番茄、150 分钟，晚间 20 点时段最集中。"},
        ]
        agent = EfficiencyAgent(StubModel(script), AutoApprove(), log_dir=RUN_DIR)
        rec = agent.run("看看我最近一天的专注情况和高效时段")

        self.assertEqual(rec["status"], RunStatus.SUCCESS)
        self.assertTrue(rec["answer"])
        self.assertEqual(len(rec["toolCalls"]), 2)
        self.assertEqual(rec["toolCalls"][0]["tool"], "query_daily_stat")
        events = [e["event"] for e in rec["logs"]]
        self.assertIn("tool_result", events)
        self.assertIn("run_end", events)

    # 2. 参数错误：首次日期格式非法被校验拦截，模型修正后继续完成
    def test_invalid_argument_then_recover(self):
        script = [
            {"action": "tool_call", "tool": "query_daily_stat",
             "arguments": {"date": "2026/11/23"}},
            {"action": "tool_call", "tool": "query_daily_stat",
             "arguments": {"date": "2026-11-23"}},
            {"action": "final", "answer": "23 日完成 5 个番茄。"},
        ]
        agent = EfficiencyAgent(StubModel(script), AutoApprove(), log_dir=RUN_DIR)
        rec = agent.run("查一下 23 号的记录")

        error_events = [e for e in rec["logs"] if e["event"] == "error"]
        self.assertTrue(any(e["errorType"] == "validation_failed" for e in error_events))
        # 非法那次不得进入成功工具调用记录
        tools_called = [c["tool"] for c in rec["toolCalls"]]
        self.assertEqual(tools_called.count("query_daily_stat"), 1)
        self.assertEqual(rec["status"], RunStatus.SUCCESS)

    # 3. 工具异常：工具抛错被捕获并回传，有限次修正后结束
    def test_tool_exception_reported(self):
        original = tools.IMPLEMENTATIONS["query_hour_distribution"]

        def broken(_args):
            raise tools.ToolExecutionError("时段分布读取失败")

        tools.IMPLEMENTATIONS["query_hour_distribution"] = broken
        try:
            script = [
                {"action": "tool_call", "tool": "query_hour_distribution", "arguments": {}},
                {"action": "final", "answer": "时段数据暂时不可用，先回答已知的日报情况。"},
            ]
            agent = EfficiencyAgent(StubModel(script), AutoApprove(), log_dir=RUN_DIR)
            rec = agent.run("看看时段分布")
        finally:
            tools.IMPLEMENTATIONS["query_hour_distribution"] = original

        error_events = [e for e in rec["logs"] if e["event"] == "error"]
        self.assertTrue(any(e["errorType"] == "tool_exception" for e in error_events))
        # 异常未把进程打崩，流程正常结束
        self.assertIn(rec["status"], (RunStatus.SUCCESS, RunStatus.FAILED))

    # 4. 步数上限：持续发起工具调用，达到最大步数后停止
    def test_max_steps_reached(self):
        script = [
            {"action": "tool_call", "tool": "query_hour_distribution", "arguments": {}}
            for _ in range(10)
        ]
        agent = EfficiencyAgent(StubModel(script), AutoApprove(),
                                max_steps=3, log_dir=RUN_DIR)
        rec = agent.run("一直查时段分布")
        self.assertEqual(rec["status"], RunStatus.LIMIT_REACHED)
        self.assertLessEqual(rec["steps"], 3)

    # 5a. 人工确认——同意：写工具执行并落盘
    def test_approval_accepted(self):
        before = len(_load().get("notes", []))
        script = [
            {"action": "tool_call", "tool": "save_summary_note",
             "arguments": {"content": "本周晚间效率最高"}},
            {"action": "final", "answer": "备注已保存。"},
        ]
        agent = EfficiencyAgent(StubModel(script), AutoApprove(), log_dir=RUN_DIR)
        rec = agent.run("把这条小结记下来")
        self.assertEqual(rec["status"], RunStatus.SUCCESS)
        self.assertEqual(len(_load().get("notes", [])), before + 1)

    # 5b. 人工确认——拒绝：写工具不执行，数据不变
    def test_approval_rejected(self):
        before = len(_load().get("notes", []))
        script = [
            {"action": "tool_call", "tool": "save_summary_note",
             "arguments": {"content": "不该被写入的备注"}},
        ]
        agent = EfficiencyAgent(StubModel(script), AutoReject(), log_dir=RUN_DIR)
        rec = agent.run("保存一条备注")
        self.assertEqual(rec["status"], RunStatus.REJECTED)
        self.assertEqual(len(_load().get("notes", [])), before)
        approval_events = [e for e in rec["logs"] if e["event"] == "approval"]
        self.assertFalse(approval_events[0]["approved"])

    # 附加：未注册工具名被程序拦截，不反射执行
    def test_unknown_tool_blocked(self):
        script = [
            {"action": "tool_call", "tool": "exec_shell", "arguments": {"cmd": "ls"}},
            {"action": "final", "answer": "已结束。"},
        ]
        agent = EfficiencyAgent(StubModel(script), AutoApprove(), log_dir=RUN_DIR)
        rec = agent.run("执行一条命令")
        error_events = [e for e in rec["logs"] if e["event"] == "error"]
        self.assertTrue(any(e["errorType"] == "validation_failed" for e in error_events))
        self.assertEqual(rec["toolCalls"], [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
