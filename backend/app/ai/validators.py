"""业务校验器 —— 【B 负责实现】。

返回 RuleError 列表，空列表表示通过。规则编号与 docs/AI输出协议.md 的表格一一对应：
技能树 T1—T8、单元目录 U1—U6、单元文档 L1—L12。
"""
from dataclasses import dataclass

from .models import SkillTreeDoc, UnitLessonDoc, UnitPlanDoc


@dataclass
class RuleError:
    rule: str    # 如 "T5"
    message: str
    path: str = ""


def validate_skill_tree(doc: SkillTreeDoc) -> list[RuleError]:
    """TODO(B)：至少实现 T5 叶节点互斥、T2 ID 唯一、T3/T4 PARENT 合法性。"""
    return []


def validate_unit_plan(doc: UnitPlanDoc, *, skill_id: str) -> list[RuleError]:
    """TODO(B)：U1 SKILL_ID 一致、U3 单元数 2—6、U4 ORDER 连续。"""
    return []


def validate_unit_lesson(doc: UnitLessonDoc, *, skill_id: str, unit_id: str,
                         plan_unit_ids: set[str]) -> list[RuleError]:
    """TODO(B)：L2 类型白名单、L7/L8 答案必须命中选项、L9 填空 ACCEPT 非空。"""
    return []
