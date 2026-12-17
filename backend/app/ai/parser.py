"""协议解析器 —— 【B 负责实现】。

对外签名固定，C 与 service 只按这个签名调用。
实现要求见 docs/AI输出协议.md 第 5 节：normalize → 状态机 → 结构对象，错误必须带行号。
"""
from .models import AIGenerationError, SkillTreeDoc, UnitLessonDoc, UnitPlanDoc

TODO = "解析器尚未实现（B 负责：docs/AI输出协议.md 第 5 节）"


def parse_skill_tree(text: str) -> SkillTreeDoc:
    raise AIGenerationError(TODO)


def parse_unit_plan(text: str) -> UnitPlanDoc:
    raise AIGenerationError(TODO)


def parse_unit_lesson(text: str) -> UnitLessonDoc:
    raise AIGenerationError(TODO)


def strip_code_fence(text: str) -> str:
    """去掉模型可能自带的 ``` 围栏。B 可以在此基础上做 normalize。"""
    t = text.strip()
    if t.startswith("```"):
        lines = t.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        t = "\n".join(lines)
    return t.strip()
