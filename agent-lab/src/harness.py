# -*- coding: utf-8 -*-
"""运行时 Harness：组织模型与工具的外围控制程序。

对应模板 2.3 / 2.4 / 2.5：
- 上下文组织：维护目标、历史决策与工具结果，逐轮带入下一次模型决策；
- 工具分发：按注册表名单分发，不按模型给的名字反射调用；
- 检查：参数 Schema、权限边界、写工具人工确认，均由程序强制执行；
- 停止控制：最大步数、总运行时限、重试上限，模型给出最终回答后再按成功标准复核；
- 可观测性：每次运行生成任务编号，记录时间、工具与参数摘要、结果、错误类型、步数、耗时与最终状态。

本模块不依赖模型外网调用：模型决策来自注入的 ModelClient（练习中为本地桩）。
"""

import json
import time
import uuid
from datetime import datetime, timezone

from . import registry, tools


class RunStatus:
    SUCCESS = "SUCCESS"
    LIMIT_REACHED = "LIMIT_REACHED"
    TIMEOUT = "TIMEOUT"
    FAILED = "FAILED"
    REJECTED = "REJECTED"


class Harness:
    def __init__(self, model, approval, max_steps=6, total_timeout_s=30.0,
                 max_retries=2, tool_timeout_s=5.0, log_dir=None):
        self.model = model
        self.approval = approval
        self.max_steps = max_steps
        self.total_timeout_s = total_timeout_s
        self.max_retries = max_retries
        self.tool_timeout_s = tool_timeout_s
        self.log_dir = log_dir

    def run(self, goal):
        task_id = uuid.uuid4().hex[:12]
        started = time.monotonic()
        started_wall = datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")

        record = {
            "taskId": task_id,
            "goal": goal,
            "startedAt": started_wall,
            "steps": 0,
            "toolCalls": [],
            "logs": [],
            "status": None,
            "answer": None,
            "error": None,
            "elapsedMs": None,
        }
        context = [{"role": "goal", "content": goal}]
        successful_tool_calls = 0
        retries = 0

        def log(event, **payload):
            entry = {"step": record["steps"], "event": event,
                     "at": datetime.now(timezone.utc).astimezone().isoformat(timespec="milliseconds")}
            entry.update(payload)
            record["logs"].append(entry)

        log("run_start", availableTools=registry.available_tool_names())

        for step in range(1, self.max_steps + 1):
            record["steps"] = step

            # 总运行时限检查
            if time.monotonic() - started > self.total_timeout_s:
                record["status"] = RunStatus.TIMEOUT
                record["error"] = "达到总运行时限"
                log("stop", reason="timeout")
                break

            # 1. 模型提出决策
            try:
                decision = self.model.decide(goal, context, registry.available_tool_names())
            except Exception as e:  # 模型侧异常归入可重试错误
                retries += 1
                log("error", errorType="model_exception", message=str(e))
                if retries > self.max_retries:
                    record["status"] = RunStatus.FAILED
                    record["error"] = "模型调用异常超过重试上限"
                    break
                context.append({"role": "system", "content": f"模型决策异常：{e}，请重新决策"})
                continue

            log("model_decision", decision=_redact(decision))

            if not isinstance(decision, dict) or "action" not in decision:
                retries = self._retry(record, context, log, retries, "决策不是合法对象", "invalid_decision")
                if retries > self.max_retries:
                    record["status"] = RunStatus.FAILED
                    record["error"] = "模型决策格式非法超过重试上限"
                    break
                continue

            action = decision["action"]

            # 2. 最终回答：程序复核成功标准，不只凭模型声称完成
            if action == "final":
                answer = decision.get("answer")
                ok = isinstance(answer, str) and answer.strip() and successful_tool_calls > 0
                if ok:
                    record["status"] = RunStatus.SUCCESS
                    record["answer"] = answer.strip()
                    log("stop", reason="final_answer_valid", toolCalls=successful_tool_calls)
                    break
                else:
                    retries = self._retry(record, context, log, retries,
                                          "最终回答为空或未基于工具结果", "invalid_answer")
                    if retries > self.max_retries:
                        record["status"] = RunStatus.FAILED
                        record["error"] = "最终回答未通过成功标准"
                        break
                continue

            # 3. 工具调用：校验工具名与参数
            if action == "tool_call":
                name = decision.get("tool")
                arguments = decision.get("arguments", {})
                valid, err = registry.validate_tool_call(name, arguments)
                if not valid:
                    retries = self._retry(record, context, log, retries, err, "validation_failed",
                                          tool=name)
                    if retries > self.max_retries:
                        record["status"] = RunStatus.FAILED
                        record["error"] = "参数校验失败超过重试上限"
                        break
                    continue

                # 4. 写工具人工确认
                if registry.requires_approval(name):
                    approved = self.approval.approve(name, arguments)
                    log("approval", tool=name, arguments=_redact(arguments), approved=approved)
                    if not approved:
                        record["status"] = RunStatus.REJECTED
                        record["error"] = "写工具被人工拒绝，未执行"
                        log("stop", reason="approval_rejected")
                        break

                # 5. 执行工具（限时 + 异常捕获）
                t0 = time.monotonic()
                try:
                    result = tools.run_tool(name, arguments)
                    elapsed = time.monotonic() - t0
                    if elapsed > self.tool_timeout_s:
                        raise TimeoutError(f"工具执行超过 {self.tool_timeout_s} 秒")
                    successful_tool_calls += 1
                    record["toolCalls"].append({"tool": name, "arguments": _redact(arguments),
                                                "result": _redact(result)})
                    log("tool_result", tool=name, elapsedMs=round(elapsed * 1000, 2),
                        result=_redact(result))
                    context.append({"role": "tool", "tool": name,
                                    "arguments": arguments, "result": result})
                except Exception as e:
                    retries = self._retry(record, context, log, retries, str(e),
                                          "tool_exception", tool=name)
                    if retries > self.max_retries:
                        record["status"] = RunStatus.FAILED
                        record["error"] = "工具异常超过重试上限"
                        break
                continue

            # 未知 action
            retries = self._retry(record, context, log, retries,
                                  f"未知 action：{action}", "unknown_action")
            if retries > self.max_retries:
                record["status"] = RunStatus.FAILED
                record["error"] = "未知决策动作超过重试上限"
                break
        else:
            # 循环正常走完未 break：达到步数上限
            if record["status"] is None:
                record["status"] = RunStatus.LIMIT_REACHED
                record["error"] = "达到最大执行步数"
                log("stop", reason="max_steps")

        record["elapsedMs"] = round((time.monotonic() - started) * 1000, 2)
        log("run_end", status=record["status"], elapsedMs=record["elapsedMs"])
        self._write_log(record)
        return record

    def _retry(self, record, context, log, retries, message, error_type, tool=None):
        retries += 1
        payload = {"errorType": error_type, "message": message, "retry": retries}
        if tool:
            payload["tool"] = tool
        log("error", **payload)
        context.append({"role": "system", "content": f"{error_type}：{message}，请修正后继续"})
        return retries

    def _write_log(self, record):
        if not self.log_dir:
            return
        self.log_dir.mkdir(parents=True, exist_ok=True)
        path = self.log_dir / f"run-{record['taskId']}.jsonl"
        with open(path, "w", encoding="utf-8") as f:
            for entry in record["logs"]:
                f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def _redact(value):
    """参数/结果摘要：去掉可能的密钥与个人信息；样例数据不含敏感字段，这里统一做截断保护。"""
    if isinstance(value, dict):
        return {k: ("<redacted>" if k.lower() in ("api_key", "token", "password") else v)
                for k, v in value.items()}
    return value
