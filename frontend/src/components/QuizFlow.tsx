import { useEffect, useMemo, useState } from "react";
import { ApiError, submitAttempt } from "../api/client";
import type { Answer, AttemptResult, Component, Option, Question } from "../api/types";

interface Props {
  courseId: string;
  unitId: string;
  quiz: Component;
  onPassed: (result: AttemptResult) => void;
}

/**
 * 一题一题做的测验：
 * - 答对才进入下一题；答错给出提示（不给正确答案），可以改了再交；
 * - 每道题通过服务端判分接口校验（不信任前端，也不下发答案）；
 * - 最后一题答对后提交整套答案，拿到通过结果。
 */
export default function QuizFlow({ courseId, unitId, quiz, onPassed }: Props) {
  const questions = useMemo(() => quiz.questions ?? [], [quiz.questions]);
  const [qIndex, setQIndex] = useState(0);
  const [selected, setSelected] = useState<string[]>([]);
  const [blank, setBlank] = useState("");
  const [checking, setChecking] = useState(false);
  const [wrongMsg, setWrongMsg] = useState("");
  const [wrongHint, setWrongHint] = useState("");
  const [wrongPick, setWrongPick] = useState<string[]>([]);
  const [justCorrect, setJustCorrect] = useState(false);
  const [answered, setAnswered] = useState<Answer[]>([]);
  const [passedResult, setPassedResult] = useState<AttemptResult | null>(null);
  const [error, setError] = useState("");

  // 切换单元/测验时重置
  useEffect(() => {
    setQIndex(0);
    setSelected([]);
    setBlank("");
    setChecking(false);
    setWrongMsg("");
    setWrongHint("");
    setWrongPick([]);
    setJustCorrect(false);
    setAnswered([]);
    setPassedResult(null);
    setError("");
  }, [quiz.componentId, unitId]);

  if (questions.length === 0) {
    return <p className="muted">本测验暂时没有题目。</p>;
  }

  const q = questions[qIndex];
  const isLast = qIndex === questions.length - 1;

  function buildAnswer(question: Question, sel: string[], text: string): Answer {
    return {
      questionId: question.questionId,
      selectedOptionIds: question.type === "fill_blank" ? [] : sel,
      text: question.type === "fill_blank" ? text.trim() : "",
    };
  }

  function canSubmit(): boolean {
    if (checking || justCorrect) return false;
    return q.type === "fill_blank" ? blank.trim().length > 0 : selected.length > 0;
  }

  function toggleOption(opt: Option) {
    if (justCorrect || checking) return;
    setWrongMsg("");
    setWrongHint("");
    setWrongPick([]);
    if (q.type === "single_choice") {
      setSelected([opt.id]);
    } else {
      setSelected((prev) => (prev.includes(opt.id) ? prev.filter((x) => x !== opt.id) : [...prev, opt.id]));
    }
  }

  /** 计算两段文本最长公共子串长度（忽略空白和标点），用来判断解析是否泄露了正确选项。 */
  function commonSubstringLength(a: string, b: string): number {
    const norm = (s: string) => s.replace(/[\s，。、；：,.;:!?！？"'“”‘’（）()《》【】]/g, "");
    const x = norm(a);
    const y = norm(b);
    if (!x || !y) return 0;
    let best = 0;
    let prevRow = new Array(y.length + 1).fill(0);
    for (let i = 1; i <= x.length; i++) {
      const row = new Array(y.length + 1).fill(0);
      for (let j = 1; j <= y.length; j++) {
        if (x[i - 1] === y[j - 1]) {
          row[j] = prevRow[j - 1] + 1;
          if (row[j] > best) best = row[j];
        }
      }
      prevRow = row;
    }
    return best;
  }

  /** 答错时尽量给“为什么不选它”的提示，但不能把正确答案说出来。 */
  function safeHint(question: Question, explanation: string, correctAnswer: string[]): string {
    const clean = (explanation || "").trim();
    // 解析里若直接点出正确选项/答案，就不展示，避免变相给答案
    const correctTexts = question.options
      .filter((o) => correctAnswer.includes(o.id))
      .map((o) => o.text.trim())
      .filter((t) => t.length >= 2);
    const knowledge = (question.knowledgePoints ?? [])
      .filter((k) => k && k.trim())
      .filter((k) => !correctTexts.some((t) => commonSubstringLength(k, t) >= 4))
      .slice(0, 2)
      .join("、");
    const fallback =
      (knowledge ? `这个选择不对，建议回顾知识点「${knowledge}」。` : "这个选择不对。") +
      "回到本节的讲解或示例里核对关键概念，再试一次。";
    if (!clean) return fallback;
    if (correctAnswer.some((c) => clean.toUpperCase().includes(c.toUpperCase()) && c.length <= 2)) {
      const letterHit = question.options.some(
        (o) => correctAnswer.includes(o.id) && new RegExp(`(^|[^A-Za-z])${o.id}([^A-Za-z]|$)`).test(clean),
      );
      if (letterHit) return fallback;
    }
    if (correctTexts.some((t) => clean.includes(t))) return fallback;
    // 解析与正确选项有大段相同表述（如把正确选项复述了一遍），同样视为泄露答案
    if (correctTexts.some((t) => commonSubstringLength(clean, t) >= 4)) return fallback;
    if (/答案|正确答案|应选|选\s*[A-D]/i.test(clean)) return fallback;
    return clean;
  }

  async function confirm() {
    if (!canSubmit()) return;
    setChecking(true);
    setError("");
    setWrongMsg("");
    setWrongHint("");
    const answer = buildAnswer(q, selected, blank);
    try {
      // 先只提交当前这一题，让服务端判定对错；未答的题在返回值里会按错算，这里只取当前题结果
      const res = await submitAttempt(courseId, unitId, [...answered, answer]);
      const mine = res.results.find((r) => r.questionId === q.questionId);
      if (!mine) {
        setError("判分结果异常，请重试");
        return;
      }
      if (mine.correct) {
        const nextAnswered = [...answered.filter((a) => a.questionId !== q.questionId), answer];
        setAnswered(nextAnswered);
        setJustCorrect(true);
        if (isLast) {
          // 最后一题答对：提交整套正确答案，通过测验
          const finalRes = await submitAttempt(courseId, unitId, nextAnswered);
          if (finalRes.passed) {
            setPassedResult(finalRes);
            onPassed(finalRes);
          } else {
            setError("答案已全部答对，但成绩未通过，请重试一次。");
            setJustCorrect(false);
          }
        }
      } else {
        setWrongMsg("回答错误");
        setWrongPick(selected);
        setWrongHint(safeHint(q, mine.explanation, mine.correctAnswer));
      }
    } catch (e) {
      setError(e instanceof ApiError ? e.message : e instanceof Error ? e.message : "提交失败，请检查网络后重试");
    } finally {
      setChecking(false);
    }
  }

  function nextQuestion() {
    if (!justCorrect || isLast) return;
    setQIndex(qIndex + 1);
    setSelected([]);
    setBlank("");
    setJustCorrect(false);
    setWrongMsg("");
    setWrongHint("");
    setWrongPick([]);
  }

  if (passedResult) {
    return (
      <div className="quiz-passed">
        <div className="quiz-passed-score">
          <span className="big-num">{passedResult.score}</span>
          <span className="muted">/ 100</span>
        </div>
        <span className="badge badge-success">测验通过</span>
        <p>
          共 {questions.length} 题全部答对，及格线 {passedResult.passScore} 分。
        </p>
        <p className="muted">已完成本单元的小测，可以继续完成本单元，解锁下一级。</p>
      </div>
    );
  }

  return (
    <div className="quiz-flow">
      <div className="quiz-progress">
        <span>
          第 <strong>{qIndex + 1}</strong> / {questions.length} 题
        </span>
        <div className="dots">
          {questions.map((item, i) => (
            <span
              key={item.questionId}
              className={
                "dot " +
                (i < qIndex || (i === qIndex && justCorrect)
                  ? "dot-done"
                  : i === qIndex
                    ? "dot-current"
                    : "")
              }
            />
          ))}
        </div>
        <span className="badge badge-soft">
          {q.type === "single_choice" ? "单选" : q.type === "multiple_choice" ? "多选" : "填空"}
        </span>
      </div>

      <h3 className="quiz-prompt">
        {qIndex + 1}. {q.prompt}
      </h3>

      {q.type === "fill_blank" ? (
        <input
          className="input quiz-blank"
          placeholder="在这里输入答案"
          value={blank}
          disabled={justCorrect || checking}
          onChange={(e) => {
            setBlank(e.target.value);
            setWrongMsg("");
            setWrongHint("");
            setWrongPick([]);
          }}
          onKeyDown={(e) => {
            if (e.key === "Enter") confirm();
          }}
        />
      ) : (
        <div className="quiz-options">
          {q.options.map((opt) => {
            const active = selected.includes(opt.id);
            const isWrongPick = !!wrongMsg && wrongPick.includes(opt.id);
            return (
              <button
                key={opt.id}
                type="button"
                className={"option " + (isWrongPick ? "option-wrong" : active ? "option-active" : "")}
                disabled={justCorrect || checking}
                onClick={() => toggleOption(opt)}
              >
                <span className={"option-mark " + (q.type === "multiple_choice" ? "square" : "")}>
                  {isWrongPick ? "✕" : active ? "✓" : opt.id}
                </span>
                <span className="option-text">{opt.text}</span>
              </button>
            );
          })}
        </div>
      )}

      {wrongMsg && (
        <div className="feedback feedback-wrong">
          <strong>✕ {wrongMsg}</strong>
          {wrongHint && <p>{wrongHint}</p>}
          <p className="feedback-tip">再想一想，修改后重新确认。</p>
        </div>
      )}

      {justCorrect && !isLast && (
        <div className="feedback feedback-correct">
          <strong>✓ 回答正确</strong>
          <p>准备进入下一题。</p>
        </div>
      )}

      {error && <div className="alert alert-error">{error}</div>}

      <div className="quiz-actions">
        {justCorrect ? (
          isLast ? (
            <span className="muted">正在结算本次测验…</span>
          ) : (
            <button type="button" className="btn btn-primary" onClick={nextQuestion}>
              下一题 →
            </button>
          )
        ) : (
          <button type="button" className="btn btn-primary" disabled={!canSubmit()} onClick={confirm}>
            {checking ? "判分中…" : "确认答案"}
          </button>
        )}
      </div>
    </div>
  );
}