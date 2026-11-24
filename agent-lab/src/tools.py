# -*- coding: utf-8 -*-
"""工具实现：只读写 agent-lab/data 下的样例数据，不连接主项目数据库。

两个只读工具供 Agent 查询统计；一个写工具用于演示人工确认分支。
工具不做权限判断（由注册表与 Harness 负责），只负责按入参读取/写入并返回结构化结果。
"""

import json
from pathlib import Path

from . import registry

DATA_FILE = Path(__file__).resolve().parent.parent / "data" / "sample_stats.json"


class ToolExecutionError(Exception):
    """工具执行期异常（数据缺失、读写失败等）。"""


def _load_data():
    try:
        with open(DATA_FILE, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError as e:
        raise ToolExecutionError(f"样例数据文件不存在：{e}")
    except json.JSONDecodeError as e:
        raise ToolExecutionError(f"样例数据解析失败：{e}")


def _save_data(data):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def query_daily_stat(arguments):
    date_str = arguments["date"]
    data = _load_data()
    day = data["daily"].get(date_str)
    if day is None:
        # 数据不存在不抛崩溃，返回空标记，由模型/上层据此说明
        return {"found": False, "date": date_str, "message": "当天无专注记录"}
    return {"found": True, "date": date_str, **day}


def query_hour_distribution(arguments):
    data = _load_data()
    distribution = data["hourDistribution"]
    if not distribution:
        return {"hours": [], "message": "暂无时段分布数据"}
    return {"hours": distribution}


def save_summary_note(arguments):
    content = arguments["content"].strip()
    data = _load_data()
    data.setdefault("notes", []).append(content)
    _save_data(data)
    return {"saved": True, "noteCount": len(data["notes"]), "content": content}


# 工具名 -> 实现函数。注册表与执行入口都从这张表取，避免按模型给的名字反射调用。
IMPLEMENTATIONS = {
    "query_daily_stat": query_daily_stat,
    "query_hour_distribution": query_hour_distribution,
    "save_summary_note": save_summary_note,
}


def run_tool(name, arguments):
    """按注册名执行工具。未知工具由注册表先拦截，这里二次兜底。"""
    if name not in IMPLEMENTATIONS:
        raise ToolExecutionError(f"工具 {name} 未实现")
    return IMPLEMENTATIONS[name](arguments)
