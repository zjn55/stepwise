"""判分：只在服务端做，答案不下发前端。

对应 docs/接口契约.md 3.6 的规则：
- 单选：集合相等且大小 1
- 多选：集合完全相等（乱序不影响），漏选/多选都算错
- 填空：strip + 按 case_sensitive 归一，命中任一 ACCEPT 即对
"""

from ..ai.models import Component, Question
from ..schemas import AnswerIn


def normalize_text(text: str, case_sensitive: bool) -> str:
    t = (text or "").strip()
    t = " ".join(t.split())  # 折叠中间多余空白
    return t if case_sensitive else t.lower()


def judge_question(q: Question, ans: AnswerIn) -> bool:
    if q.type == "fill_blank":
        got = normalize_text(ans.text, q.case_sensitive)
        if not got:
            return False
        return any(
            got == normalize_text(a, q.case_sensitive) for a in q.accepted_answers
        )
    # 选择题：单选与多选都用集合相等判定，单选由数据保证只有一个正确答案
    picked = set(ans.selected_option_ids or [])
    return picked == set(q.answer)


def grade(quiz: Component, answers: list[AnswerIn]) -> tuple[int, list[dict]]:
    """返回 (百分制得分, 每题结果)。未作答的题按错算。"""
    by_id = {a.question_id: a for a in answers}
    results: list[dict] = []
    correct_count = 0
    for q in quiz.questions:
        ans = by_id.get(q.question_id) or AnswerIn(question_id=q.question_id)
        ok = judge_question(q, ans)
        correct_count += 1 if ok else 0
        results.append(
            {
                "question_id": q.question_id,
                "correct": ok,
                "correct_answer": q.answer
                if q.type != "fill_blank"
                else q.accepted_answers[:1],
                "explanation": q.explanation,
            }
        )
    total = len(quiz.questions) or 1
    score = round(correct_count * 100 / total)
    return score, results
