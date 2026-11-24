# -*- coding: utf-8 -*-
"""工具注册表：维护允许调用的工具清单、参数 Schema 与权限边界。

关键限制由程序在此强制执行，不能只写在提示词里：
- 只允许调用本表内的工具名，模型生成的任意函数名/命令一律拒绝；
- 入参按类型、必填、取值范围/格式校验；
- 标注工具是否修改数据、是否需要人工确认；
- 只读工具自动执行，写工具必须经 ApprovalGate 确认。
"""

from datetime import date


class ToolSchemaError(Exception):
    """工具未注册或参数不合法。"""


# 工具 Schema 表。params 描述字段类型、必填与约束；
# writes 表示是否修改本地样例数据；requires_approval 表示执行前是否需人工确认。
TOOL_SCHEMAS = {
    "query_daily_stat": {
        "description": "按日期查询当天专注统计（完成数、中断数、专注分钟、效率得分）。只读。",
        "writes": False,
        "requires_approval": False,
        "params": {
            "date": {
                "type": "string",
                "required": True,
                "format": "YYYY-MM-DD",
                "description": "要查询的日期，必须为合法日历日期",
            }
        },
    },
    "query_hour_distribution": {
        "description": "查询近 30 天各时段（小时）的番茄数与专注分钟分布。只读。",
        "writes": False,
        "requires_approval": False,
        "params": {},
    },
    "save_summary_note": {
        "description": "把一条效率小结备注写入本地样例数据。写操作，执行前必须经人工确认。",
        "writes": True,
        "requires_approval": True,
        "params": {
            "content": {
                "type": "string",
                "required": True,
                "max_length": 200,
                "description": "备注内容，非空且不超过 200 字",
            }
        },
    },
}


def available_tool_names():
    return list(TOOL_SCHEMAS.keys())


def _validate_date(value):
    if not isinstance(value, str):
        return False, "date 必须为字符串"
    try:
        date.fromisoformat(value)
    except ValueError:
        return False, "date 格式应为 YYYY-MM-DD"
    return True, None


def _validate_content(value):
    if not isinstance(value, str) or not value.strip():
        return False, "content 必须为非空字符串"
    if len(value) > 200:
        return False, "content 超过 200 字上限"
    return True, None


_VALIDATORS = {
    "date": _validate_date,
    "content": _validate_content,
}


def validate_tool_call(name, arguments):
    """校验工具名与参数。返回 (ok, error_message)。

    未知工具名、缺少必填字段、类型或取值不符、多余字段均判为不合法。
    """
    if name not in TOOL_SCHEMAS:
        return False, f"工具 {name} 未在允许清单内，禁止调用"
    schema = TOOL_SCHEMAS[name]
    if not isinstance(arguments, dict):
        return False, "arguments 必须为对象"

    params = schema["params"]
    for field, rule in params.items():
        if rule["required"] and field not in arguments:
            return False, f"缺少必填参数 {field}"
        if field in arguments:
            ok, err = _VALIDATORS[field](arguments[field])
            if not ok:
                return False, f"参数 {field} 不合法：{err}"

    # 拒绝 Schema 之外的多余字段，防止模型塞入未定义参数
    extra = set(arguments.keys()) - set(params.keys())
    if extra:
        return False, f"存在未定义参数：{', '.join(sorted(extra))}"
    return True, None


def is_write_tool(name):
    return TOOL_SCHEMAS[name]["writes"]


def requires_approval(name):
    return TOOL_SCHEMAS[name]["requires_approval"]
