"""判分规则单测：单选 / 多选（乱序、漏选、多选）/ 填空（大小写、空格）。"""

from app.ai.models import Component, Option, Question
from app.schemas import AnswerIn
from app.services.grading import grade, judge_question, normalize_text


def _q(qid, qtype, answer=None, accepted=None, case_sensitive=False):
    return Question(
        question_id=qid,
        type=qtype,
        prompt="x",
        options=[
            Option(id="A", text="a"),
            Option(id="B", text="b"),
            Option(id="C", text="c"),
            Option(id="D", text="d"),
        ],
        answer=answer or [],
        accepted_answers=accepted or [],
        case_sensitive=case_sensitive,
    )


def test_single_choice():
    q = _q("q1", "single_choice", answer=["B"])
    assert judge_question(q, AnswerIn(question_id="q1", selected_option_ids=["B"]))
    assert not judge_question(q, AnswerIn(question_id="q1", selected_option_ids=["A"]))
    assert not judge_question(
        q, AnswerIn(question_id="q1", selected_option_ids=["B", "C"])
    )


def test_multiple_choice_order_insensitive():
    q = _q("q2", "multiple_choice", answer=["A", "B", "D"])
    assert judge_question(
        q, AnswerIn(question_id="q2", selected_option_ids=["D", "A", "B"])
    )
    assert not judge_question(
        q, AnswerIn(question_id="q2", selected_option_ids=["A", "B"])
    )  # 漏选
    assert not judge_question(
        q, AnswerIn(question_id="q2", selected_option_ids=["A", "B", "C", "D"])
    )  # 多选


def test_fill_blank_case_and_space():
    q = _q("q3", "fill_blank", accepted=["-l", "-al"], case_sensitive=False)
    assert judge_question(q, AnswerIn(question_id="q3", text=" -L "))
    assert judge_question(q, AnswerIn(question_id="q3", text="-al"))
    assert not judge_question(q, AnswerIn(question_id="q3", text="-la"))
    assert not judge_question(q, AnswerIn(question_id="q3", text=""))


def test_fill_blank_case_sensitive():
    q = _q("q4", "fill_blank", accepted=["PWD"], case_sensitive=True)
    assert judge_question(q, AnswerIn(question_id="q4", text="PWD"))
    assert not judge_question(q, AnswerIn(question_id="q4", text="pwd"))


def test_grade_unanswered_counts_as_wrong():
    quiz = Component(
        component_id="c",
        type="quiz",
        title="t",
        pass_score=80,
        questions=[
            _q("q1", "single_choice", answer=["B"]),
            _q("q2", "fill_blank", accepted=["ls"]),
        ],
    )
    score, results = grade(
        quiz, [AnswerIn(question_id="q1", selected_option_ids=["B"])]
    )
    assert score == 50
    assert results[1]["correct"] is False


def test_normalize_text_folds_inner_spaces():
    assert normalize_text("  ls   -l  ", False) == "ls -l"
