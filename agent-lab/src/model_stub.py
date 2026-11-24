# -*- coding: utf-8 -*-
"""模型决策客户端抽象与本地脚本桩。

模板 2.3 允许两种接入方式：接入支持工具调用的模型接口，或约定可由程序解析的 JSON 调用格式。
本练习采用后者：模型侧每轮返回一个 JSON 对象——
- 工具调用：{"action": "tool_call", "tool": "<工具名>", "arguments": {...}}
- 最终回答：{"action": "final", "answer": "<结论>"}

未配置真实模型 Key、且本机不具备外网调用条件时，由 StubModel 按预设脚本给出决策，
用于确定性地验证 Agent 循环、校验、执行、回传与停止控制。真实接入 DeepSeek 时，
可在 ModelClient 实现里改为 OpenAI 兼容的 function calling：模型在 tool_calls 中
给出工具名与参数，程序解析后走同一条校验—执行—回传链路，Harness 无需改动。
"""


class ModelClient:
    """模型决策客户端接口。"""

    def decide(self, goal, context, tool_names):
        """根据目标与当前上下文返回决策 dict。"""
        raise NotImplementedError


class StubModel(ModelClient):
    """按脚本顺序返回决策的本地桩，测试与演示共用。

    scripted: 决策 dict 列表；每调用一次 decide 取下一条；取完后默认结束。
    """

    def __init__(self, scripted):
        self.scripted = list(scripted)
        self.calls = 0

    def decide(self, goal, context, tool_names):
        if self.calls < len(self.scripted):
            decision = self.scripted[self.calls]
        else:
            decision = {"action": "final", "answer": "已获取所需信息，流程结束。"}
        self.calls += 1
        return decision
