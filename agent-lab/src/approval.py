# -*- coding: utf-8 -*-
"""人工确认闸门：写工具执行前展示操作内容与影响，由用户明确同意后才执行。

拒绝或等待超时均不执行；只读工具不经此闸门。
"""


class ApprovalGate:
    """确认闸门接口。"""

    def approve(self, tool_name, arguments):
        """返回 True 表示同意执行，False 表示拒绝。"""
        raise NotImplementedError


class AutoApprove(ApprovalGate):
    """测试/演示用：自动同意。"""

    def approve(self, tool_name, arguments):
        return True


class AutoReject(ApprovalGate):
    """测试用：自动拒绝。"""

    def approve(self, tool_name, arguments):
        return False


class InteractiveApproval(ApprovalGate):
    """交互式：控制台展示操作内容与影响，等待用户输入同意。"""

    def approve(self, tool_name, arguments):
        print(f"[确认] 即将执行写工具 {tool_name}，参数：{arguments}")
        print("[确认] 影响：会修改本地样例备注数据，不连接主项目数据库。")
        answer = input("同意执行？输入 yes 确认，其他任意输入拒绝：").strip().lower()
        return answer == "yes"
