"""协议解析器（ai-format v1）—— B 负责。

实现 docs/AI输出协议.md 第 1、2、3、4、5 节：
normalize 换行 → 逐行扫描 → 显式状态机（TOP / COMPONENT / QUESTION / BODY）
→ 收集字段 → 遇 END_* 闭合块 → 产出 Pydantic 模型。

分工：只做词法 / 结构，不做业务规则（业务规则在 validators.py）。
失败一律抛 ParseError（AIGenerationError 的子类），错误信息带行号；
service._generate 捕获 AIGenerationError 后把 errors 拼进重试提示词。
"""

from __future__ import annotations

import hashlib
import logging
import re
from typing import Literal

from .models import (
    AIGenerationError,
    Component,
    Option,
    Question,
    ResourceLink,
    SkillNode,
    SkillTreeDoc,
    UnitLessonDoc,
    UnitPlanDoc,
    UnitPlanItem,
)

log = logging.getLogger("ai.parser")

DocType = Literal["SKILL_TREE", "UNIT_PLAN", "UNIT_LESSON"]

# 行级正则
_FIELD_RE = re.compile(r"^([A-Z][A-Z0-9_]*):(?:\s?(.*))?$")
_DOC_RE = re.compile(r"^DOC:\s*([A-Z_]+)$")
_NODE_RE = re.compile(r"^NODE:\s*([A-Za-z_]+)$")
_UNIT_RE = re.compile(r"^UNIT:\s*(\S+)$")
_COMP_RE = re.compile(r"^COMPONENT:\s*([A-Za-z_]+)$")
_QUESTION_RE = re.compile(r"^QUESTION:\s*(\S+)$")
_BODY_RE = re.compile(r"^BODY:\s*$")

_LIST_SEP = re.compile(r"[,，、]")


class ParseError(AIGenerationError):
    """词法 / 结构错误（带行号）。继承 AIGenerationError，重试链与异常映射照常工作。"""

    def __init__(self, message: str, line: int | None = None):
        self.line = line
        loc = f"第 {line} 行" if line is not None else "文档"
        text = f"{loc}：{message}"
        super().__init__(text, errors=[f"[PARSE] {text}"])


# --------------------------------------------------------------------------
# 行级工具
# --------------------------------------------------------------------------


def _split_lines(text: str) -> list[tuple[int, str]]:
    """换行归一（\\r\\n / \\r → \\n）并按 1 起始编号。"""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    return list(enumerate(text.split("\n"), 1))


def _marker(s: str) -> tuple[str | None, str]:
    """识别独占一行的保留标记（s 已去首尾空白），返回 (标记名, 参数)。

    不是保留标记返回 (None, "")。注意必须在 `KEY: value` 之前判断，
    因为 `DOC: SKILL_TREE` 同样满足 `KEY: value` 的字面形状。
    """
    if s == "END_DOC":
        return "END_DOC", ""
    if s == "END_NODE":
        return "END_NODE", ""
    if s == "END_UNIT":
        return "END_UNIT", ""
    if s == "END_COMPONENT":
        return "END_COMPONENT", ""
    if s == "END_QUESTION":
        return "END_QUESTION", ""
    if s == "END_BODY":
        return "END_BODY", ""
    m = _DOC_RE.match(s)
    if m:
        return "DOC", m.group(1)
    m = _NODE_RE.match(s)
    if m:
        return "NODE", m.group(1)
    m = _UNIT_RE.match(s)
    if m:
        return "UNIT", m.group(1)
    m = _COMP_RE.match(s)
    if m:
        return "COMPONENT", m.group(1)
    m = _QUESTION_RE.match(s)
    if m:
        return "QUESTION", m.group(1)
    if _BODY_RE.match(s):
        return "BODY", ""
    return None, ""


def _field(s: str, lineno: int) -> tuple[str, str]:
    """把一行解析成 (KEY, value)；不是合法字段行则带行号报错。"""
    m = _FIELD_RE.match(s)
    if not m:
        raise ParseError(
            f"无法识别的行（字段必须写成半角冒号的 KEY: value）：{s[:40]}", lineno
        )
    return m.group(1), (m.group(2) or "").strip()


def _int(val: str, key: str, lineno: int) -> int:
    try:
        return int(str(val).strip())
    except (TypeError, ValueError):
        raise ParseError(f"{key} 必须是整数，实际为「{val}」", lineno) from None


def _bool(val: str, key: str, lineno: int) -> bool:
    v = str(val).strip().lower()
    if v in ("true", "1", "yes", "是"):
        return True
    if v in ("false", "0", "no", "否", ""):
        return False
    raise ParseError(f"{key} 必须是 true / false，实际为「{val}」", lineno)


def _split_list(val: str) -> list[str]:
    return [x.strip() for x in _LIST_SEP.split(val or "") if x.strip()]


def _eof_line(lines: list[tuple[int, str]]) -> int | None:
    return lines[-1][0] if lines else None


# --------------------------------------------------------------------------
# 入口：自动判类型
# --------------------------------------------------------------------------


def detect_doc_type(text: str) -> DocType:
    """读第一条非空行 `DOC: <TYPE>`，返回文档类型。"""
    for lineno, raw in _split_lines(strip_code_fence(text)):
        s = raw.strip()
        if not s:
            continue
        mk, ma = _marker(s)
        if mk == "DOC" and ma in ("SKILL_TREE", "UNIT_PLAN", "UNIT_LESSON"):
            return ma  # type: ignore[return-value]
        raise ParseError(
            f"第一条非空行必须是 DOC: SKILL_TREE / UNIT_PLAN / UNIT_LESSON，实际为「{s[:30]}」",
            lineno,
        )
    raise ParseError("文档为空，缺少 DOC 头", None)


# --------------------------------------------------------------------------
# 文档一：SKILL_TREE
# --------------------------------------------------------------------------


def parse_skill_tree(text: str) -> SkillTreeDoc:
    """解析 SKILL_TREE 文档；只做词法/结构，业务规则交给 validate_skill_tree。"""
    lines = _split_lines(strip_code_fence(text))
    pos = 0
    seen_doc = False
    seen_end = False
    doc_line: int | None = None
    job_title = ""
    job_summary = ""
    tree_id = ""
    raw_nodes: list[SkillNode] = []

    while pos < len(lines):
        lineno, raw = lines[pos]
        pos += 1
        s = raw.strip()
        if not s:
            continue
        mk, ma = _marker(s)
        if seen_end:
            raise ParseError("END_DOC 之后还有多余内容", lineno)
        if not seen_doc:
            if mk != "DOC":
                raise ParseError("第一条非空行必须是 DOC: SKILL_TREE", lineno)
            if ma != "SKILL_TREE":
                raise ParseError(f"这份文本不是 SKILL_TREE（DOC: {ma}）", lineno)
            seen_doc = True
            doc_line = lineno
            continue
        if mk == "END_DOC":
            seen_end = True
            continue
        if mk == "NODE":
            node, pos = _parse_node(lines, pos, lineno, ma)
            raw_nodes.append(node)
            continue
        if mk is not None:
            raise ParseError(f"顶层不允许出现标记「{s[:24]}」", lineno)
        key, val = _field(s, lineno)
        if key == "VERSION":
            _int(val, "VERSION", lineno)
        elif key == "JOB_TITLE":
            job_title = val
        elif key == "JOB_SUMMARY":
            job_summary = val
        elif key == "TREE_ID":
            tree_id = val
        else:
            log.warning("第 %d 行：未知字段 %s，已忽略", lineno, key)

    if not seen_doc:
        raise ParseError("文档为空，缺少 DOC: SKILL_TREE", None)
    if not seen_end:
        raise ParseError("缺少 END_DOC（输出可能被截断）", _eof_line(lines))
    if not job_title:
        raise ParseError("缺少必填字段 JOB_TITLE", doc_line)

    # 组装两级树：分类保持在顶层；技能挂进所属分类的 children（找不到父分类的技能留在顶层，交给 T4 报错）
    cats = [n for n in raw_nodes if n.kind == "category"]
    skills = [n for n in raw_nodes if n.kind == "skill"]
    cat_map = {c.id: c for c in cats}
    top: list[SkillNode] = list(cats)
    for sk in skills:
        if sk.parent_id and sk.parent_id in cat_map:
            cat_map[sk.parent_id].children.append(sk)
        else:
            top.append(sk)

    if not tree_id:
        digest = hashlib.sha1(
            f"{job_title}\n{job_summary}".encode("utf-8")
        ).hexdigest()[:8]
        tree_id = f"tree_{digest}"
    return SkillTreeDoc(
        tree_id=tree_id, title=job_title, summary=job_summary, nodes=top
    )


def _parse_node(
    lines: list[tuple[int, str]], pos: int, start_line: int, kind_arg: str
) -> tuple[SkillNode, int]:
    kind = kind_arg.strip().upper()
    if kind not in ("CATEGORY", "SKILL"):
        raise ParseError(
            f"NODE 类型只允许 CATEGORY / SKILL，实际为「{kind_arg}」", start_line
        )
    fields: dict[str, tuple[str, int]] = {}
    keys = {
        "ID",
        "NAME",
        "PARENT",
        "DESCRIPTION",
        "RELEVANCE",
        "PRIORITY",
        "PREREQUISITES",
    }
    while True:
        if pos >= len(lines):
            raise ParseError(f"NODE({kind}) 块未闭合，缺少 END_NODE", start_line)
        lineno, raw = lines[pos]
        pos += 1
        s = raw.strip()
        if not s:
            continue
        mk, _ = _marker(s)
        if mk == "END_NODE":
            break
        if mk is not None:
            raise ParseError(
                f"NODE({kind}) 块未闭合，缺少 END_NODE（第 {lineno} 行遇到「{s[:24]}」）",
                start_line,
            )
        key, val = _field(s, lineno)
        if key in keys:
            fields[key] = (val, lineno)
        else:
            log.warning("第 %d 行：未知字段 %s，已忽略", lineno, key)

    node_id = fields.get("ID", ("", start_line))[0].strip()
    name = fields.get("NAME", ("", start_line))[0].strip()
    if not node_id:
        raise ParseError(f"NODE({kind}) 缺少必填字段 ID", start_line)
    if not name:
        raise ParseError(f"NODE({kind}) 缺少必填字段 NAME", start_line)

    parent_raw = fields.get("PARENT", ("-", start_line))[0].strip()
    parent_id = None if parent_raw in ("", "-") else parent_raw

    priority = 3
    if "PRIORITY" in fields:
        pval, pline = fields["PRIORITY"]
        priority = _int(pval, "PRIORITY", pline)

    prereqs_raw = fields.get("PREREQUISITES", ("-", start_line))[0].strip()
    prereqs = [] if prereqs_raw in ("", "-") else _split_list(prereqs_raw)

    if kind == "CATEGORY":
        return SkillNode(
            id=node_id, kind="category", name=name, description="", parent_id=parent_id
        ), pos
    return SkillNode(
        id=node_id,
        kind="skill",
        name=name,
        description=fields.get("DESCRIPTION", ("", start_line))[0],
        parent_id=parent_id,
        prerequisites=prereqs,
        job_relevance=fields.get("RELEVANCE", ("", start_line))[0],
        priority=priority,
    ), pos


# --------------------------------------------------------------------------
# 文档二：UNIT_PLAN
# --------------------------------------------------------------------------


def parse_unit_plan(text: str) -> UnitPlanDoc:
    """解析 UNIT_PLAN 文档；UNIT_COUNT 与实际块数不一致属结构错误（U2），在此报出。"""
    lines = _split_lines(strip_code_fence(text))
    pos = 0
    seen_doc = False
    seen_end = False
    doc_line: int | None = None
    skill_id = ""
    skill_name = ""
    unit_count: int | None = None
    unit_count_line: int | None = None
    units: list[UnitPlanItem] = []

    while pos < len(lines):
        lineno, raw = lines[pos]
        pos += 1
        s = raw.strip()
        if not s:
            continue
        mk, ma = _marker(s)
        if seen_end:
            raise ParseError("END_DOC 之后还有多余内容", lineno)
        if not seen_doc:
            if mk != "DOC":
                raise ParseError("第一条非空行必须是 DOC: UNIT_PLAN", lineno)
            if ma != "UNIT_PLAN":
                raise ParseError(f"这份文本不是 UNIT_PLAN（DOC: {ma}）", lineno)
            seen_doc = True
            doc_line = lineno
            continue
        if mk == "END_DOC":
            seen_end = True
            continue
        if mk == "UNIT":
            unit, pos = _parse_unit(lines, pos, lineno, ma)
            units.append(unit)
            continue
        if mk is not None:
            raise ParseError(f"顶层不允许出现标记「{s[:24]}」", lineno)
        key, val = _field(s, lineno)
        if key == "VERSION":
            _int(val, "VERSION", lineno)
        elif key == "SKILL_ID":
            skill_id = val
        elif key == "SKILL_NAME":
            skill_name = val
        elif key == "UNIT_COUNT":
            unit_count_line = lineno
            unit_count = _int(val, "UNIT_COUNT", lineno)
        else:
            log.warning("第 %d 行：未知字段 %s，已忽略", lineno, key)

    if not seen_doc:
        raise ParseError("文档为空，缺少 DOC: UNIT_PLAN", None)
    if not seen_end:
        raise ParseError("缺少 END_DOC（输出可能被截断）", _eof_line(lines))
    if not skill_id:
        raise ParseError("缺少必填字段 SKILL_ID", doc_line)
    if not skill_name:
        raise ParseError("缺少必填字段 SKILL_NAME", doc_line)
    if unit_count is None:
        raise ParseError("缺少必填字段 UNIT_COUNT", doc_line)
    if unit_count != len(units):
        raise ParseError(
            f"[U2] UNIT_COUNT={unit_count} 与实际 UNIT 块数 {len(units)} 不一致",
            unit_count_line,
        )
    return UnitPlanDoc(skill_id=skill_id, skill_name=skill_name, units=units)


def _parse_unit(
    lines: list[tuple[int, str]], pos: int, start_line: int, unit_id: str
) -> tuple[UnitPlanItem, int]:
    title = ""
    order: int | None = None
    minutes: int | None = None
    objectives: list[str] = []
    scope_raw = ""
    while True:
        if pos >= len(lines):
            raise ParseError(f"UNIT({unit_id}) 块未闭合，缺少 END_UNIT", start_line)
        lineno, raw = lines[pos]
        pos += 1
        s = raw.strip()
        if not s:
            continue
        mk, _ = _marker(s)
        if mk == "END_UNIT":
            break
        if mk is not None:
            raise ParseError(
                f"UNIT({unit_id}) 块未闭合，缺少 END_UNIT（第 {lineno} 行遇到「{s[:24]}」）",
                start_line,
            )
        key, val = _field(s, lineno)
        if key == "TITLE":
            title = val
        elif key == "ORDER":
            order = _int(val, "ORDER", lineno)
        elif key == "ESTIMATED_MINUTES":
            minutes = _int(val, "ESTIMATED_MINUTES", lineno)
        elif key == "OBJECTIVE":
            if val:
                objectives.append(val)
        elif key == "SCOPE":
            scope_raw = val
        elif key == "PASS_RULE":
            pass  # 协议占位字段，模型里没有对应存储字段
        else:
            log.warning("第 %d 行：未知字段 %s，已忽略", lineno, key)

    if not title:
        raise ParseError(f"UNIT({unit_id}) 缺少必填字段 TITLE", start_line)
    if order is None:
        raise ParseError(f"UNIT({unit_id}) 缺少必填字段 ORDER", start_line)
    if minutes is None:
        raise ParseError(f"UNIT({unit_id}) 缺少必填字段 ESTIMATED_MINUTES", start_line)
    return UnitPlanItem(
        unit_id=unit_id,
        title=title,
        order=order,
        learning_objectives=objectives,
        scope=_split_list(scope_raw),
        estimated_minutes=minutes,
    ), pos


# --------------------------------------------------------------------------
# 文档三：UNIT_LESSON
# --------------------------------------------------------------------------


def parse_unit_lesson(text: str) -> UnitLessonDoc:
    """解析 UNIT_LESSON 文档；只做词法/结构，业务规则交给 validate_unit_lesson。"""
    lines = _split_lines(strip_code_fence(text))
    pos = 0
    seen_doc = False
    seen_end = False
    doc_line: int | None = None
    skill_id = ""
    unit_id = ""
    unit_title = ""
    comps: list[Component] = []

    while pos < len(lines):
        lineno, raw = lines[pos]
        pos += 1
        s = raw.strip()
        if not s:
            continue
        mk, ma = _marker(s)
        if seen_end:
            raise ParseError("END_DOC 之后还有多余内容", lineno)
        if not seen_doc:
            if mk != "DOC":
                raise ParseError("第一条非空行必须是 DOC: UNIT_LESSON", lineno)
            if ma != "UNIT_LESSON":
                raise ParseError(f"这份文本不是 UNIT_LESSON（DOC: {ma}）", lineno)
            seen_doc = True
            doc_line = lineno
            continue
        if mk == "END_DOC":
            seen_end = True
            continue
        if mk == "COMPONENT":
            comp, pos = _parse_component(lines, pos, lineno, ma)
            comps.append(comp)
            continue
        if mk is not None:
            raise ParseError(f"顶层不允许出现标记「{s[:24]}」", lineno)
        key, val = _field(s, lineno)
        if key == "VERSION":
            _int(val, "VERSION", lineno)
        elif key == "SKILL_ID":
            skill_id = val
        elif key == "UNIT_ID":
            unit_id = val
        elif key == "TITLE":
            unit_title = val
        else:
            log.warning("第 %d 行：未知字段 %s，已忽略", lineno, key)

    if not seen_doc:
        raise ParseError("文档为空，缺少 DOC: UNIT_LESSON", None)
    if not seen_end:
        raise ParseError("缺少 END_DOC（输出可能被截断）", _eof_line(lines))
    if not skill_id:
        raise ParseError("缺少必填字段 SKILL_ID", doc_line)
    if not unit_id:
        raise ParseError("缺少必填字段 UNIT_ID", doc_line)
    if not unit_title:
        raise ParseError("缺少必填字段 TITLE", doc_line)
    return UnitLessonDoc(
        skill_id=skill_id, unit_id=unit_id, unit_title=unit_title, components=comps
    )


def _parse_component(
    lines: list[tuple[int, str]], pos: int, start_line: int, type_arg: str
) -> tuple[Component, int]:
    """COMPONENT 块状态机：COMPONENT（字段）→ BODY（原样正文）/ QUESTION（题目）。"""
    ctype = type_arg.strip().lower()
    if ctype not in ("lesson", "example", "quiz"):
        raise ParseError(
            f"[L2] COMPONENT 类型只允许 lesson / example / quiz，实际为「{type_arg}」",
            start_line,
        )

    state = "COMPONENT"  # COMPONENT | BODY | QUESTION
    comp_id = ""
    title = ""
    body = ""
    resource_title = ""
    resource_url = ""
    pass_score = 80
    allow_retry = True
    questions: list[Question] = []

    body_lines: list[str] = []
    body_start = start_line
    q_fields: dict[str, tuple[str, int]] = {}
    q_options: list[tuple[str, int]] = []
    q_accepts: list[tuple[str, int]] = []
    q_id = ""
    q_start = start_line

    while pos < len(lines):
        lineno, raw = lines[pos]
        pos += 1
        s = raw.strip()

        # ---------- 状态：BODY（原样保留缩进与空行，只做 \ 转义还原）----------
        if state == "BODY":
            if s == "END_BODY":
                body = "\n".join(body_lines)
                state = "COMPONENT"
                continue
            if raw.startswith("\\"):
                body_lines.append(raw[1:])
                continue
            mk, _ = _marker(s)
            if mk is not None:
                if mk.startswith("END_"):
                    # 在 BODY 内遇到外层结束标记：说明漏写了 END_BODY，定位到 BODY 起始行
                    raise ParseError(
                        f"BODY 块未闭合，缺少 END_BODY（第 {lineno} 行遇到「{s[:24]}」）",
                        body_start,
                    )
                raise ParseError(
                    f"BODY 内出现未转义的保留标记「{s[:24]}」（正文中确需出现请在该行行首加 \\）",
                    lineno,
                )
            body_lines.append(raw)
            continue

        if not s:
            continue
        mk, ma = _marker(s)

        # ---------- 状态：QUESTION ----------
        if state == "QUESTION":
            if mk == "END_QUESTION":
                questions.append(
                    _build_question(q_id, q_fields, q_options, q_accepts, q_start)
                )
                q_fields, q_options, q_accepts = {}, [], []
                state = "COMPONENT"
                continue
            if mk is not None:
                raise ParseError(
                    f"QUESTION({q_id}) 块未闭合，缺少 END_QUESTION（第 {lineno} 行遇到「{s[:24]}」）",
                    q_start,
                )
            key, val = _field(s, lineno)
            if key == "OPTION":
                q_options.append((val, lineno))
            elif key == "ACCEPT":
                q_accepts.append((val, lineno))
            elif key in (
                "TYPE",
                "DIFFICULTY",
                "PROMPT",
                "ANSWER",
                "BLANK_COUNT",
                "CASE_SENSITIVE",
                "EXPLANATION",
                "KNOWLEDGE",
            ):
                q_fields[key] = (val, lineno)
            else:
                log.warning("第 %d 行：未知字段 %s，已忽略", lineno, key)
            continue

        # ---------- 状态：COMPONENT ----------
        if mk == "END_COMPONENT":
            if not comp_id:
                raise ParseError(f"COMPONENT({ctype}) 缺少必填字段 ID", start_line)
            resource = None
            if resource_title or resource_url:
                resource = ResourceLink(title=resource_title, url=resource_url)
            return Component(
                component_id=comp_id,
                type=ctype,
                title=title,  # type: ignore[arg-type]
                body="" if ctype == "quiz" else body,
                resource=resource,
                pass_score=pass_score,
                allow_retry=allow_retry,
                required=True,
                questions=questions if ctype == "quiz" else [],
            ), pos
        if mk == "QUESTION":
            if ctype != "quiz":
                raise ParseError(
                    f"只有 quiz 组件内可以出现 QUESTION 块（当前为 {ctype}）", lineno
                )
            state = "QUESTION"
            q_id = ma
            q_start = lineno
            q_fields, q_options, q_accepts = {}, [], []
            continue
        if mk == "BODY":
            if ctype == "quiz":
                raise ParseError("quiz 组件不应包含 BODY", lineno)
            state = "BODY"
            body_lines = []
            body_start = lineno
            continue
        if mk is not None:
            raise ParseError(
                f"COMPONENT({ctype or comp_id}) 块未闭合，缺少 END_COMPONENT"
                f"（第 {lineno} 行遇到「{s[:24]}」）",
                start_line,
            )
        key, val = _field(s, lineno)
        if key == "ID":
            comp_id = val
        elif key == "TITLE":
            title = val
        elif key == "PASS_SCORE":
            pass_score = _int(val, "PASS_SCORE", lineno)
        elif key == "ALLOW_RETRY":
            allow_retry = _bool(val, "ALLOW_RETRY", lineno)
        elif key == "RESOURCE_TITLE":
            resource_title = val
        elif key == "RESOURCE_URL":
            resource_url = val
        else:
            log.warning("第 %d 行：未知字段 %s，已忽略", lineno, key)

    # EOF 仍未闭合
    if state == "BODY":
        raise ParseError("BODY 块未闭合，缺少 END_BODY", body_start)
    if state == "QUESTION":
        raise ParseError(f"QUESTION({q_id}) 块未闭合，缺少 END_QUESTION", q_start)
    raise ParseError(
        f"COMPONENT({ctype or comp_id}) 块未闭合，缺少 END_COMPONENT", start_line
    )


def _build_question(
    qid: str,
    fields: dict[str, tuple[str, int]],
    options_raw: list[tuple[str, int]],
    accepts_raw: list[tuple[str, int]],
    start_line: int,
) -> Question:
    if not qid:
        raise ParseError("QUESTION 缺少题目 id", start_line)

    qtype, type_line = fields.get("TYPE", ("", start_line))
    qtype = qtype.strip().lower()
    if qtype not in ("single_choice", "multiple_choice", "fill_blank"):
        raise ParseError(
            f"QUESTION({qid}) 的 TYPE 只允许 single_choice / multiple_choice / fill_blank，"
            f"实际为「{qtype}」",
            type_line,
        )

    prompt, prompt_line = fields.get("PROMPT", ("", start_line))
    if not prompt.strip():
        raise ParseError(f"QUESTION({qid}) 缺少必填字段 PROMPT", prompt_line)
    prompt = prompt.strip()

    difficulty, diff_line = fields.get("DIFFICULTY", ("easy", start_line))
    difficulty = (difficulty or "easy").strip().lower()
    if difficulty not in ("easy", "medium", "hard"):
        raise ParseError(
            f"QUESTION({qid}) 的 DIFFICULTY 只允许 easy / medium / hard，实际为「{difficulty}」",
            diff_line,
        )

    options: list[Option] = []
    for raw_opt, opt_line in options_raw:
        if "|" not in raw_opt:
            raise ParseError(
                f"OPTION 格式应为「A | 选项文本」，实际为「{raw_opt}」", opt_line
            )
        oid, otext = raw_opt.split("|", 1)
        oid, otext = oid.strip(), otext.strip()
        if not oid or not otext:
            raise ParseError(f"OPTION 的 id 与文本都不能为空：「{raw_opt}」", opt_line)
        options.append(Option(id=oid, text=otext))

    if qtype == "fill_blank":
        answer: list[str] = []
        accepted = [v.strip() for v, _ in accepts_raw if v.strip()]
        bc_raw, bc_line = fields.get("BLANK_COUNT", ("", start_line))
        if bc_raw.strip():
            blank_count = _int(bc_raw, "BLANK_COUNT", bc_line)
        else:
            blank_count = prompt.count("____") or 1
        if blank_count <= 0:
            blank_count = 1
    else:
        ans_raw = fields.get("ANSWER", ("", start_line))[0].strip()
        answer = [] if ans_raw in ("", "-") else _split_list(ans_raw)
        accepted = []
        blank_count = 0

    cs_raw, cs_line = fields.get("CASE_SENSITIVE", ("false", start_line))
    case_sensitive = _bool(cs_raw, "CASE_SENSITIVE", cs_line)

    explanation = fields.get("EXPLANATION", ("", start_line))[0].strip()
    knowledge = _split_list(fields.get("KNOWLEDGE", ("", start_line))[0])

    return Question(
        question_id=qid,
        type=qtype,  # type: ignore[arg-type]
        difficulty=difficulty,  # type: ignore[arg-type]
        prompt=prompt,
        options=options,
        blank_count=blank_count,
        answer=answer,
        accepted_answers=accepted,
        case_sensitive=case_sensitive,
        explanation=explanation,
        knowledge_points=knowledge,
    )


# --------------------------------------------------------------------------
# 围栏清理（service 在 parse 前也会调用；parse_* 内部再调一次保证幂等）
# --------------------------------------------------------------------------


def strip_code_fence(text: str) -> str:
    """去掉模型可能自带的 ``` 围栏。幂等。"""
    t = text.strip()
    if t.startswith("```"):
        lines = t.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        t = "\n".join(lines)
    return t.strip()
