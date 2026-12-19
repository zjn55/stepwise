"""业务校验器（ai-format v1）—— B 负责。

规则编号与 docs/AI输出协议.md 的表格一一对应：
技能树 T1—T8、单元目录 U1—U6、单元文档 L1—L12。

约定：返回 RuleError 列表，空列表表示通过。会阻断并触发重试的规则进列表；
协议里标「warning / 提示」的规则只在日志里记一笔（或按协议就地截断/归档），不进列表。
"""

from __future__ import annotations

import difflib
import ipaddress
import logging
import re
from dataclasses import dataclass
from urllib.parse import urlsplit

from .models import Question, SkillNode, SkillTreeDoc, UnitLessonDoc, UnitPlanDoc

log = logging.getLogger("ai.validators")

# T5 用：去掉这些修饰词后再判断技能名是否互相包含
_NAME_NOISE = (
    "基础",
    "入门",
    "进阶",
    "高级",
    "初级",
    "精通",
    "实战",
    "概述",
    "简介",
    "概念",
    "核心",
    "常用",
    "基本",
    "初步",
    "系统",
    "全面",
    "快速",
    "原理",
    "知识",
    "掌握",
    "学习",
)

# L11 用：题干/选项里出现这些即视为正文逃逸
_RESERVED_MARKERS = (
    "DOC:",
    "END_DOC",
    "NODE:",
    "END_NODE",
    "UNIT:",
    "END_UNIT",
    "COMPONENT:",
    "END_COMPONENT",
    "QUESTION:",
    "END_QUESTION",
    "BODY:",
    "END_BODY",
)

_PASS_SCORE_TIERS = (60, 70, 80, 90)

# L14 用：占位域名 / 不可作为公开资料链接的后缀
_PLACEHOLDER_HOSTS = (
    "example.com",
    "www.example.com",
    "example.org",
    "www.example.org",
    "example.net",
    "www.example.net",
    "test.com",
    "www.test.com",
)
_PLACEHOLDER_PREFIXES = (
    "yourdomain.",
    "your-site.",
    "yoursite.",
    "your-website.",
    "yourwebsite.",
    "website.",
    "placeholder.",
)
_BAD_HOST_SUFFIXES = (".local", ".test", ".invalid", ".example", ".localhost")
_HOST_LABEL_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$")
_TLD_RE = re.compile(r"^[a-z]{2,24}$")


@dataclass
class RuleError:
    rule: str  # 如 "T5"
    message: str
    path: str = ""


# --------------------------------------------------------------------------
# 小工具
# --------------------------------------------------------------------------


def _squash(s: str) -> str:
    """小写、去空白与常见连接符。"""
    return re.sub(r"[\s\-_·/]+", "", s or "").lower()


def _core(s: str) -> str:
    """在 _squash 基础上去掉「基础 / 入门 / 进阶」等修饰词。"""
    out = _squash(s)
    for w in _NAME_NOISE:
        out = out.replace(w, "")
    return out


def _skills_contained(a: SkillNode, b: SkillNode) -> bool:
    """T5：两个技能名是否存在包含关系。"""
    ac, bc = _core(a.name), _core(b.name)
    if ac and bc and (ac in bc or bc in ac):
        return True
    ar, br = _squash(a.name), _squash(b.name)
    if ar and br and ar != br and (ar in br or br in ar):
        return True
    return False


def _has_reserved(text: str) -> str | None:
    for w in _RESERVED_MARKERS:
        if w in (text or ""):
            return w
    return None


def _resource_url_problem(raw_url: str) -> str | None:
    """L14：返回 URL 不合法的原因；合法返回 None。"""
    url = (raw_url or "").strip()
    if not url:
        return "RESOURCE_URL 不能为空"
    if len(url) > 500:
        return "RESOURCE_URL 长度不能超过 500 字符"
    if any(ch.isspace() or ord(ch) < 32 for ch in url):
        return "RESOURCE_URL 不能包含空白或控制字符"
    try:
        parsed = urlsplit(url)
    except ValueError:
        return "RESOURCE_URL 不是合法的 URL"
    if parsed.scheme.lower() not in ("http", "https"):
        return "RESOURCE_URL 必须以 http:// 或 https:// 开头"
    if not parsed.netloc or not parsed.hostname:
        return "RESOURCE_URL 缺少域名"
    if parsed.username or parsed.password:
        return "RESOURCE_URL 不允许包含账号密码"
    try:
        port = parsed.port
    except ValueError:
        return "RESOURCE_URL 的端口不合法"
    if port is not None and not (1 <= port <= 65535):
        return "RESOURCE_URL 的端口不合法"
    host = parsed.hostname.rstrip(".").lower()
    if host == "localhost" or host.endswith(_BAD_HOST_SUFFIXES):
        return f"RESOURCE_URL 不能使用本地或保留域名（{host}）"
    try:
        ipaddress.ip_address(host)
    except ValueError:
        pass
    else:
        return "RESOURCE_URL 不能直接使用 IP 地址"
    if "." not in host:
        return f"RESOURCE_URL 的域名不完整（{host}）"
    if host in _PLACEHOLDER_HOSTS or host.startswith(_PLACEHOLDER_PREFIXES):
        return f"RESOURCE_URL 不能使用占位域名（{host}）"
    labels = host.split(".")
    if any(not _HOST_LABEL_RE.match(label) for label in labels):
        return f"RESOURCE_URL 的域名格式不合法（{host}）"
    if not _TLD_RE.match(labels[-1]):
        return f"RESOURCE_URL 的顶级域不合法（{host}）"
    return None


# --------------------------------------------------------------------------
# 文档一：SKILL_TREE（T1—T8）
# --------------------------------------------------------------------------


def validate_skill_tree(doc: SkillTreeDoc) -> list[RuleError]:
    """SKILL_TREE 业务校验。空列表 = 通过。"""
    errors: list[RuleError] = []
    all_nodes = doc.flat()
    cats = [n for n in all_nodes if n.kind == "category"]
    skills = [n for n in all_nodes if n.kind == "skill"]
    cat_ids = {c.id for c in cats}

    # T1 规模
    if len(cats) < 1:
        errors.append(RuleError("T1", "技能树至少需要 1 个 CATEGORY", "nodes"))
    if len(skills) < 3:
        errors.append(
            RuleError(
                "T1", f"技能树至少需要 3 个 SKILL，实际 {len(skills)} 个", "nodes"
            )
        )

    # T2 所有 ID 全局唯一
    seen: set[str] = set()
    for idx, n in enumerate(all_nodes):
        if n.id in seen:
            errors.append(
                RuleError(
                    "T2",
                    f"ID「{n.id}」重复出现，所有 ID 必须全局唯一",
                    f"nodes[{idx}].id",
                )
            )
        seen.add(n.id)

    # T3 CATEGORY 的 PARENT 必须是 - 或另一个 CATEGORY
    for idx, n in enumerate(all_nodes):
        if n.kind != "category":
            continue
        if n.parent_id is not None and (
            n.parent_id not in cat_ids or n.parent_id == n.id
        ):
            errors.append(
                RuleError(
                    "T3",
                    f"分类「{n.name}」的 PARENT「{n.parent_id}」必须是 - 或已存在的 CATEGORY",
                    f"nodes[{idx}].parent_id",
                )
            )

    # T4 SKILL 的 PARENT 必须存在且为 CATEGORY
    for idx, n in enumerate(all_nodes):
        if n.kind != "skill":
            continue
        if not n.parent_id:
            errors.append(
                RuleError(
                    "T4",
                    f"技能「{n.name}」缺少 PARENT，必须指向一个 CATEGORY",
                    f"nodes[{idx}].parent_id",
                )
            )
        elif n.parent_id not in cat_ids:
            errors.append(
                RuleError(
                    "T4",
                    f"技能「{n.name}」的 PARENT「{n.parent_id}」不是已存在的 CATEGORY",
                    f"nodes[{idx}].parent_id",
                )
            )

    # T5 叶节点互斥：任意两个 SKILL 的 NAME 不得存在包含关系
    for i in range(len(skills)):
        for j in range(i + 1, len(skills)):
            a, b = skills[i], skills[j]
            if _skills_contained(a, b):
                errors.append(
                    RuleError(
                        "T5",
                        f"技能「{a.name}」与「{b.name}」存在包含关系，叶节点不允许互相包含",
                        "nodes",
                    )
                )

    # T6 一个 SKILL 的 DESCRIPTION 不得完整包含另一个 SKILL 的 NAME
    for i, a in enumerate(skills):
        ad = _squash(a.description)
        if not ad:
            continue
        for j, b in enumerate(skills):
            if i == j:
                continue
            bn = _squash(b.name)
            if len(bn) >= 2 and bn in ad:
                errors.append(
                    RuleError(
                        "T6",
                        f"技能「{a.name}」的 DESCRIPTION 完整包含了技能名「{b.name}」",
                        f"nodes[{i}].description",
                    )
                )

    # T7 PREREQUISITES 里的 id 必须存在且不是自己
    for idx, n in enumerate(skills):
        for p in n.prerequisites:
            if p == n.id:
                errors.append(
                    RuleError(
                        "T7",
                        f"技能「{n.name}」的 PREREQUISITES 不能包含自己",
                        f"nodes[{idx}].prerequisites",
                    )
                )
            elif p not in seen:
                errors.append(
                    RuleError(
                        "T7",
                        f"技能「{n.name}」的 PREREQUISITES「{p}」不存在",
                        f"nodes[{idx}].prerequisites",
                    )
                )

    # T8 PRIORITY 1—5，越界截断取最近值（不失败）
    for n in all_nodes:
        if not (1 <= n.priority <= 5):
            clamped = max(1, min(5, n.priority))
            log.warning(
                "T8: 「%s」的 PRIORITY=%s 越界，已截断为 %s",
                n.name,
                n.priority,
                clamped,
            )
            n.priority = clamped

    return errors


# --------------------------------------------------------------------------
# 文档二：UNIT_PLAN（U1—U6；U2 由 parser 在结构层检查）
# --------------------------------------------------------------------------


def validate_unit_plan(doc: UnitPlanDoc, *, skill_id: str) -> list[RuleError]:
    """UNIT_PLAN 业务校验。空列表 = 通过。"""
    errors: list[RuleError] = []

    # U1 SKILL_ID 必须与请求一致（防串题）
    if doc.skill_id != skill_id:
        errors.append(
            RuleError(
                "U1",
                f"SKILL_ID 不一致：请求为「{skill_id}」，文档为「{doc.skill_id}」",
                "skill_id",
            )
        )

    units = doc.units
    n = len(units)

    # U3 单元数量 2—6
    if n < 2 or n > 6:
        errors.append(RuleError("U3", f"单元数量必须在 2—6 之间，实际 {n} 个", "units"))

    # U4 unit_id 唯一、ORDER 从 1 连续递增
    ids = [u.unit_id for u in units]
    for i, uid in enumerate(ids):
        if uid in ids[:i]:
            errors.append(
                RuleError("U4", f"unit_id「{uid}」重复", f"units[{i}].unit_id")
            )
    orders = [u.order for u in units]
    if sorted(orders) != list(range(1, n + 1)):
        errors.append(
            RuleError(
                "U4", f"ORDER 必须从 1 连续递增无跳号，实际为 {orders}", "units[].order"
            )
        )

    # U5 每单元至少 1 条 OBJECTIVE、非空 SCOPE、ESTIMATED_MINUTES 5—120 整数
    for i, u in enumerate(units):
        if not any(o and o.strip() for o in u.learning_objectives):
            errors.append(
                RuleError(
                    "U5",
                    f"单元「{u.title}」至少需要 1 条 OBJECTIVE",
                    f"units[{i}].learning_objectives",
                )
            )
        if not any(s and s.strip() for s in u.scope):
            errors.append(
                RuleError(
                    "U5", f"单元「{u.title}」的 SCOPE 不能为空", f"units[{i}].scope"
                )
            )
        m = u.estimated_minutes
        if isinstance(m, bool) or not isinstance(m, int) or not (5 <= m <= 120):
            errors.append(
                RuleError(
                    "U5",
                    f"单元「{u.title}」的 ESTIMATED_MINUTES 必须是 5—120 的整数，实际 {m}",
                    f"units[{i}].estimated_minutes",
                )
            )

    # U6 单元标题去重（相似度 > 0.9 视为重复）
    for i in range(n):
        for j in range(i + 1, n):
            a, b = units[i].title, units[j].title
            ratio = difflib.SequenceMatcher(None, _squash(a), _squash(b)).ratio()
            if ratio > 0.9:
                errors.append(
                    RuleError(
                        "U6",
                        f"单元标题重复（相似度 {ratio:.2f}）：「{a}」与「{b}」",
                        f"units[{i}].title",
                    )
                )

    return errors


# --------------------------------------------------------------------------
# 文档三：UNIT_LESSON（L1—L12）
# --------------------------------------------------------------------------


def validate_unit_lesson(
    doc: UnitLessonDoc, *, skill_id: str, unit_id: str, plan_unit_ids: set[str]
) -> list[RuleError]:
    """UNIT_LESSON 业务校验。空列表 = 通过。"""
    errors: list[RuleError] = []

    # L1 SKILL_ID / UNIT_ID 必须与请求一致
    if doc.skill_id != skill_id:
        errors.append(
            RuleError(
                "L1",
                f"SKILL_ID 不一致：请求为「{skill_id}」，文档为「{doc.skill_id}」",
                "skill_id",
            )
        )
    if doc.unit_id != unit_id:
        errors.append(
            RuleError(
                "L1",
                f"UNIT_ID 不一致：请求为「{unit_id}」，文档为「{doc.unit_id}」",
                "unit_id",
            )
        )
    elif plan_unit_ids and doc.unit_id not in plan_unit_ids:
        errors.append(
            RuleError(
                "L1", f"UNIT_ID「{doc.unit_id}」不在本课程的单元目录中", "unit_id"
            )
        )

    comps = doc.components

    # L2 类型白名单（模型 Literal 已挡；此处再兜一层，防绕过 parser 直接构造对象）
    for i, c in enumerate(comps):
        if c.type not in ("lesson", "example", "quiz"):
            errors.append(
                RuleError(
                    "L2",
                    f"组件类型「{c.type}」不允许，只允许 lesson / example / quiz",
                    f"components[{i}].type",
                )
            )

    # L3 组件数量 3—8；至少 1 个 lesson、恰有 1 个 quiz
    n = len(comps)
    if n < 3 or n > 8:
        errors.append(
            RuleError("L3", f"组件数量必须在 3—8 之间，实际 {n} 个", "components")
        )
    if not any(c.type == "lesson" for c in comps):
        errors.append(RuleError("L3", "至少需要 1 个 lesson 组件", "components"))
    quizzes = [c for c in comps if c.type == "quiz"]
    if len(quizzes) == 0:
        errors.append(RuleError("L3", "必须有 1 个 quiz 组件", "components"))
    elif len(quizzes) > 1:
        errors.append(
            RuleError(
                "L3", f"只能有 1 个 quiz 组件，实际 {len(quizzes)} 个", "components"
            )
        )

    # L4 comp_id 唯一；TITLE 非空
    seen_ids: set[str] = set()
    for i, c in enumerate(comps):
        if c.component_id in seen_ids:
            errors.append(
                RuleError(
                    "L4",
                    f"component_id「{c.component_id}」重复",
                    f"components[{i}].component_id",
                )
            )
        seen_ids.add(c.component_id)
        if not (c.title or "").strip():
            errors.append(
                RuleError(
                    "L4",
                    f"组件「{c.component_id}」缺少 TITLE",
                    f"components[{i}].title",
                )
            )

    for i, c in enumerate(comps):
        path = f"components[{i}]"
        if c.type in ("lesson", "example"):
            # L5 非空 BODY；超过单页上限截断并记 warning（lesson 2700 字，example 1800 字）
            limit = 2700 if c.type == "lesson" else 1800
            if not (c.body or "").strip():
                errors.append(
                    RuleError(
                        "L5",
                        f"{c.type} 组件「{c.component_id}」的 BODY 不能为空",
                        f"{path}.body",
                    )
                )
            elif len(c.body) > limit:
                log.warning(
                    "L5: 组件「%s」的 BODY 长度 %d 超过 %d，已截断（warning）",
                    c.component_id,
                    len(c.body),
                    limit,
                )
                c.body = c.body[:limit]

            # L13 / L14：每个 lesson / example 必须带 1 条标题 + 链接，且链接格式/域名合法
            if c.resource is None:
                errors.append(
                    RuleError(
                        "L13",
                        f"{c.type} 组件「{c.component_id}」缺少 RESOURCE_TITLE / RESOURCE_URL",
                        f"{path}.resource",
                    )
                )
            else:
                title = (c.resource.title or "").strip()
                url = (c.resource.url or "").strip()
                if not title:
                    errors.append(
                        RuleError(
                            "L13",
                            f"{c.type} 组件「{c.component_id}」的 RESOURCE_TITLE 不能为空",
                            f"{path}.resource.title",
                        )
                    )
                else:
                    if not (2 <= len(title) <= 80):
                        errors.append(
                            RuleError(
                                "L13",
                                f"{c.type} 组件「{c.component_id}」的 RESOURCE_TITLE 长度必须为 2—80 字，实际 {len(title)} 字",
                                f"{path}.resource.title",
                            )
                        )
                    bad_title = _has_reserved(title)
                    if bad_title:
                        errors.append(
                            RuleError(
                                "L13",
                                f"{c.type} 组件「{c.component_id}」的 RESOURCE_TITLE 出现保留标记「{bad_title}」",
                                f"{path}.resource.title",
                            )
                        )
                if not url:
                    errors.append(
                        RuleError(
                            "L13",
                            f"{c.type} 组件「{c.component_id}」的 RESOURCE_URL 不能为空",
                            f"{path}.resource.url",
                        )
                    )
                else:
                    problem = _resource_url_problem(url)
                    if problem:
                        errors.append(
                            RuleError(
                                "L14",
                                f"{c.type} 组件「{c.component_id}」：{problem}",
                                f"{path}.resource.url",
                            )
                        )
        elif c.type == "quiz":
            if c.resource is not None:
                errors.append(
                    RuleError(
                        "L13",
                        f"quiz 组件「{c.component_id}」不得包含 RESOURCE_TITLE / RESOURCE_URL",
                        f"{path}.resource",
                    )
                )
            # L6 quiz 题量 2—6；PASS_SCORE 取 60/70/80/90 最近档
            if not (2 <= len(c.questions) <= 6):
                errors.append(
                    RuleError(
                        "L6",
                        f"quiz 题量必须在 2—6 之间，实际 {len(c.questions)} 道",
                        f"{path}.questions",
                    )
                )
            if c.pass_score not in _PASS_SCORE_TIERS:
                nearest = min(
                    _PASS_SCORE_TIERS, key=lambda x: (abs(x - c.pass_score), x)
                )
                log.warning(
                    "L6: quiz PASS_SCORE=%s 不在 %s 中，已归入最近档 %s",
                    c.pass_score,
                    _PASS_SCORE_TIERS,
                    nearest,
                )
                c.pass_score = nearest
            for qi, q in enumerate(c.questions):
                _validate_question(errors, q, f"{path}.questions[{qi}]")

    return errors


def _validate_question(errors: list[RuleError], q: Question, path: str) -> None:
    """单题规则：L7 / L8 / L9 / L10 / L11（L12 仅提示，不做硬校验）。"""
    qid = q.question_id
    opt_ids = [o.id for o in q.options]

    if q.type == "single_choice":
        # L7 恰 4 个选项；ANSWER 恰 1 个且命中选项 id
        if len(q.options) != 4:
            errors.append(
                RuleError(
                    "L7",
                    f"{qid}：单选必须恰有 4 个 OPTION，实际 {len(q.options)} 个",
                    f"{path}.options",
                )
            )
        if len(q.answer) != 1:
            errors.append(
                RuleError(
                    "L7",
                    f"{qid}：单选 ANSWER 必须恰好 1 个，实际 {len(q.answer)} 个",
                    f"{path}.answer",
                )
            )
        for a in q.answer:
            if a not in opt_ids:
                errors.append(
                    RuleError(
                        "L7",
                        f"{qid}：ANSWER「{a}」不是任何选项的 id（可选 {opt_ids}）",
                        f"{path}.answer",
                    )
                )

    elif q.type == "multiple_choice":
        # L8 3—5 个选项；ANSWER ≥2 且全部命中；全选仅 warning
        if not (3 <= len(q.options) <= 5):
            errors.append(
                RuleError(
                    "L8",
                    f"{qid}：多选 OPTION 必须为 3—5 个，实际 {len(q.options)} 个",
                    f"{path}.options",
                )
            )
        if len(q.answer) < 2:
            errors.append(
                RuleError(
                    "L8",
                    f"{qid}：多选 ANSWER 至少 2 个，实际 {len(q.answer)} 个",
                    f"{path}.answer",
                )
            )
        for a in q.answer:
            if a not in opt_ids:
                errors.append(
                    RuleError(
                        "L8",
                        f"{qid}：ANSWER「{a}」不是任何选项的 id（可选 {opt_ids}）",
                        f"{path}.answer",
                    )
                )
        if opt_ids and len(set(q.answer)) == len(set(opt_ids)) and len(q.answer) >= 2:
            log.warning("L8: %s 多选答案选了全部选项，区分度为零（warning）", qid)

    elif q.type == "fill_blank":
        # L9 ACCEPT 至少 1 条非空；____ 数量与 BLANK_COUNT 不等只 warning
        accepts = [a for a in q.accepted_answers if a and a.strip()]
        if not accepts:
            errors.append(
                RuleError(
                    "L9",
                    f"{qid}：填空至少需要 1 条非空 ACCEPT",
                    f"{path}.accepted_answers",
                )
            )
        blanks = (q.prompt or "").count("____")
        if blanks != q.blank_count:
            log.warning(
                "L9: %s 题干中 ____ 数量 %d 与 BLANK_COUNT=%d 不一致（warning）",
                qid,
                blanks,
                q.blank_count,
            )

    # L10 EXPLANATION 非空；KNOWLEDGE 至少 1 项
    if not (q.explanation or "").strip():
        errors.append(
            RuleError("L10", f"{qid}：EXPLANATION 不能为空", f"{path}.explanation")
        )
    if not any(k and k.strip() for k in q.knowledge_points):
        errors.append(
            RuleError(
                "L10", f"{qid}：KNOWLEDGE 至少需要 1 项", f"{path}.knowledge_points"
            )
        )

    # L11 题干、选项文本内不得出现保留标记（防正文逃逸）
    bad = _has_reserved(q.prompt)
    if bad:
        errors.append(
            RuleError("L11", f"{qid}：题干中出现保留标记「{bad}」", f"{path}.prompt")
        )
    for oi, o in enumerate(q.options):
        bad = _has_reserved(o.text)
        if bad:
            errors.append(
                RuleError(
                    "L11",
                    f"{qid}：选项 {o.id} 文本中出现保留标记「{bad}」",
                    f"{path}.options[{oi}].text",
                )
            )
