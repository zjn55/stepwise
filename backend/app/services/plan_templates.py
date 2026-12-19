"""内置成熟学习计划模板（v1.3）。

模板本身只提供一段完整学习描述；使用模板创建项目时仍走统一输入与 AI 技能树生成链路。
"""

from __future__ import annotations

PLAN_TEMPLATES: list[dict] = [
    {
        "id": "cet4_1000_words",
        "title": "大学英语四级 · 1000 核心词",
        "category": "英语",
        "description": "面向四级备考，从高频词到常用搭配，循序渐进背会 1000 个核心单词。",
        "recommended_weeks": 4,
        "prompt": (
            "我想准备大学英语四级考试，目标是背会并会用 1000 个四级核心英文单词，"
            "目前词汇基础比较薄弱，希望从高频词开始，循序渐进地学习。"
        ),
    },
    {
        "id": "cet6_vocabulary",
        "title": "大学英语六级核心词汇",
        "category": "英语",
        "description": "面向六级考试的高频词汇与常见搭配，按主题分组学习，兼顾阅读理解。",
        "recommended_weeks": 5,
        "prompt": (
            "我想备考大学英语六级，需要系统学习六级核心词汇和常见搭配，"
            "同时提升阅读中的词汇理解能力，请从基础到进阶安排。"
        ),
    },
    {
        "id": "math_foundations",
        "title": "大学数学基础",
        "category": "数学",
        "description": "覆盖高等数学与线性代数的核心概念、计算方法和典型例题，零基础可学。",
        "recommended_weeks": 6,
        "prompt": (
            "我想系统补大学数学基础，包括高等数学和线性代数的核心概念、常用计算和典型例题，"
            "目前基础比较薄弱，希望从最基础的知识一点点学起。"
        ),
    },
    {
        "id": "cs_foundations",
        "title": "计算机基础",
        "category": "计算机",
        "description": "面向计算机专业入门，梳理计算机组成、操作系统、网络与数据结构基础。",
        "recommended_weeks": 6,
        "prompt": (
            "我想系统学习计算机基础知识，包括计算机组成、操作系统、计算机网络和数据结构的基本概念，"
            "目前是入门阶段，希望循序渐进、思路清晰地学明白。"
        ),
    },
]

_BY_ID = {item["id"]: item for item in PLAN_TEMPLATES}


def get_plan_template(template_id: str) -> dict | None:
    return _BY_ID.get(template_id)


def list_plan_templates() -> list[dict]:
    return PLAN_TEMPLATES
