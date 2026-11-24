# -*- coding: utf-8 -*-
"""Agent 薄封装：对外暴露单 Agent 入口，持有模型客户端与 Harness。

本实验为单 Agent：由模型根据目标和工具结果决定下一步，Harness 负责程序侧的
校验、执行、回传、停止控制与日志；不引入多 Agent 或外部框架。
"""

from .approval import ApprovalGate, AutoApprove
from .harness import Harness
from .model_stub import ModelClient


class EfficiencyAgent:
    def __init__(self, model: ModelClient, approval: ApprovalGate = None, **harness_kwargs):
        self.model = model
        self.approval = approval or AutoApprove()
        self.harness = Harness(self.model, self.approval, **harness_kwargs)

    def run(self, goal: str):
        return self.harness.run(goal)
