import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ApiError, getReviewQuestions, submitReviewAttempt } from "../api/client";
import type { ReviewAnswer, ReviewAttemptResult, ReviewQuestion } from "../api/types";
import RichBody from "../components/RichBody";
import { useLibrary } from "../components/Layout";

type Draft = { selected: string[]; text: string };

const TYPE_LABEL: Record<ReviewQuestion["type"], string> = {
  single_choice: "单选",
  multiple_choice: "多选",
  fill_blank: "填空",
};

function errText(e: unknown, fallback: string): string {
  if (e instanceof ApiError) return e.message;
  if (e instanceof Error) return e.message;
  return fallback;
}

function formatGiven(q: ReviewQuestion | undefined, draft: Draft | undefined): string {
  if (!q || !draft) return "未作答";
  if (q.type === "fill_blank") return draft.text.trim() || "未作答";
  const picked = q.options.filter((o) => draft.selected.includes(o.id));
  return picked.length ? picked.map((o) => `${o.id}. ${o.text}`).join("；") : "未作答";
}

function formatCorrect(q: ReviewQuestion | undefined, ids: string[]): string {
  if (!q) return ids.join(" / ");
  if (q.type === "fill_blank") return ids.join(" / ");
  const texts = ids.map((id) => {
    const opt = q.options.find((o) => o.id === id);
    return opt ? `${id}. ${opt.text}` : id;
  });
  return texts.join("；");
}

export default function ReviewPage() {
  const { projectId } = useParams<{ projectId: string }>();
  const { projects, loading: libraryLoading } = useLibrary();
  const project = projects.find((p) => p.id === projectId);
  const [count, setCount] = useState(5);
  const [items, setItems] = useState<ReviewQuestion[]>([]);
  const [available, setAvailable] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [index, setIndex] = useState(0);
  const [answers, setAnswers] = useState<Record<string, Draft>>({});
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState("");
  const [result, setResult] = useState<ReviewAttemptResult | null>(null);

  async function load(n: number) {
    if (!projectId) {
      setLoading(false);
      return;
    }
    setLoading(true);
    setError("");
    setSubmitError("");
    setResult(null);
    setAnswers({});
    setIndex(0);
    try {
      const res = await getReviewQuestions(projectId, n);
      setItems(res.items);
      setAvailable(res.available);
    } catch (e) {
      setError(errText(e, "暂时无法抽取复习题，请稍后重试"));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    if (libraryLoading) return;
    if (!projectId || !project) {
      setLoading(false);
      return;
    }
    void load(count);
    // 进入某条学习路径时按默认数量抽题
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [libraryLoading, projectId, project?.id]);

  const q = items[index];
  const draft = q ? answers[q.reviewItemId] ?? { selected: [], text: "" } : { selected: [], text: "" };
  const answeredCount = items.filter((item) => {
    const a = answers[item.reviewItemId];
    if (!a) return false;
    return item.type === "fill_blank" ? a.text.trim().length > 0 : a.selected.length > 0;
  }).length;
  const unanswered = items.length - answeredCount;
  const isLast = index === items.length - 1;

  function setDraft(patch: Partial<Draft>) {
    if (!q) return;
    setSubmitError("");
    setAnswers((prev) => ({
      ...prev,
      [q.reviewItemId]: { ...(prev[q.reviewItemId] ?? { selected: [], text: "" }), ...patch },
    }));
  }

  function toggleOption(optId: string) {
    if (!q) return;
    if (q.type === "single_choice") {
      setDraft({ selected: [optId] });
    } else {
      const has = draft.selected.includes(optId);
      setDraft({
        selected: has ? draft.selected.filter((x) => x !== optId) : [...draft.selected, optId],
      });
    }
  }

  async function submit() {
    if (submitting || unanswered > 0 || !projectId) return;
    setSubmitting(true);
    setSubmitError("");
    const payload: ReviewAnswer[] = items.map((item) => {
      const a = answers[item.reviewItemId] ?? { selected: [], text: "" };
      return {
        reviewItemId: item.reviewItemId,
        selectedOptionIds: item.type === "fill_blank" ? [] : a.selected,
        text: item.type === "fill_blank" ? a.text.trim() : "",
      };
    });
    try {
      const res = await submitReviewAttempt(projectId, payload);
      setResult(res);
      window.scrollTo(0, 0);
    } catch (e) {
      setSubmitError(errText(e, "提交失败，请检查网络后重试"));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <section className="history-page review-page">
      <header className="page-head">
        <div>
          <Link className="back-link" to="/paths">
            ← 返回我的路径
          </Link>
          <span className="eyebrow">温故知新 · 当前路径</span>
          <h1>复习巩固</h1>
          <p className="lead">
            {project
              ? `正在复习「${project.jobTitle}」：只抽取这条学习路径下已完成单元的小测题，检验一下哪些知识点还记得牢。`
              : "只抽取当前学习路径下已完成单元的小测题，检验一下哪些知识点还记得牢。"}
          </p>
        </div>
        <div className="page-head-art" aria-hidden="true">
          <span>常回头</span>
          <strong>记得更牢！</strong>
        </div>
      </header>

      {libraryLoading ? (
        <div className="empty-card">
          <p role="status">正在加载学习路径…</p>
        </div>
      ) : !project ? (
        <div className="empty-card">
          <p>找不到这条学习路径，可能它已被归档或不存在。</p>
          <Link className="btn btn-primary" to="/paths">
            返回我的路径
          </Link>
        </div>
      ) : loading ? (
        <div className="empty-card">
          <p role="status">正在抽取这条路径的复习题…</p>
        </div>
      ) : error ? (
        <div className="empty-card">
          <p role="alert">{error}</p>
          <button type="button" className="btn btn-primary" onClick={() => void load(count)}>
            重新抽取
          </button>
        </div>
      ) : result ? (
        <div className="review-result">
          <div className="review-result-head">
            <div className="review-score-ring">
              <b>{result.score}</b>
              <span>分</span>
            </div>
            <div>
              <h2>本次复习完成</h2>
              <p className="muted">
                共 {result.total} 题，答对 <strong>{result.correct}</strong> 题。
                {result.score >= 80 ? " 掌握得不错，继续保持！" : " 错题解析在下面，回头看看对应知识点吧。"}
              </p>
              <div className="row-gap" style={{ marginTop: 12 }}>
                <button type="button" className="btn btn-primary" onClick={() => void load(count)}>
                  再练一组
                </button>
                <Link className="btn btn-ghost" to="/history">
                  查看学习记录
                </Link>
              </div>
            </div>
          </div>

          {!!result.unlockedTitles?.length && (
            <div role="status" className="alert alert-success">
              <Link to="/history">🏅 解锁成就 · {result.unlockedTitles.join("、")}　查看成就 →</Link>
            </div>
          )}

          <div className="review-result-list">
            {result.results.map((r, i) => {
              const origin = items.find((x) => x.reviewItemId === r.reviewItemId);
              return (
                <article key={r.reviewItemId} className={"review-result-card " + (r.correct ? "is-correct" : "is-wrong")}>
                  <div className="review-result-top">
                    <span className={"badge " + (r.correct ? "badge-success" : "badge-danger")}>
                      {r.correct ? "✓ 答对" : "✕ 答错"}
                    </span>
                    <span className="badge badge-soft">{r.unitTitle}</span>
                    <span className="muted small">第 {i + 1} 题</span>
                  </div>
                  <div className="review-result-prompt">
                    <RichBody text={origin?.prompt ?? r.questionId} />
                  </div>
                  <p className="review-answer-line">
                    <span>你的答案：</span>
                    {formatGiven(origin, answers[r.reviewItemId])}
                  </p>
                  {!r.correct && (
                    <p className="review-answer-line correct">
                      <span>正确答案：</span>
                      {formatCorrect(origin, r.correctAnswer)}
                    </p>
                  )}
                  {r.explanation && (
                    <div className="feedback feedback-info">
                      <strong>解析</strong>
                      <p>{r.explanation}</p>
                    </div>
                  )}
                </article>
              );
            })}
          </div>
        </div>
      ) : items.length === 0 ? (
        <div className="empty-card">
          <p>这条路径还没有可以复习的题目。</p>
          <p className="muted">先完成这条路径下至少一个单元的学习和小测，这里就会把做过的题整理成复习题。</p>
          <Link className="btn btn-primary" to="/paths">
            返回我的路径
          </Link>
        </div>
      ) : (
        <>
          <div className="review-toolbar">
            <div>
              <span className="badge badge-primary">题库共 {available} 题</span>
              <span className="muted small">本次抽取 {items.length} 题</span>
            </div>
            <div className="row-gap">
              <label className="muted small" htmlFor="review-count">
                每组题数
              </label>
              <select
                id="review-count"
                className="input review-count"
                value={count}
                onChange={(e) => {
                  const n = Number(e.target.value);
                  setCount(n);
                  void load(n);
                }}
              >
                {[5, 10, 20].map((n) => (
                  <option key={n} value={n}>
                    {n} 题
                  </option>
                ))}
              </select>
              <button type="button" className="btn btn-ghost btn-small" onClick={() => void load(count)}>
                换一组
              </button>
            </div>
          </div>

          <div className="review-card">
            <div className="quiz-progress">
              <span>
                第 <strong>{index + 1}</strong> / {items.length} 题
              </span>
              <div className="dots">
                {items.map((item, i) => {
                  const a = answers[item.reviewItemId];
                  const done =
                    !!a && (item.type === "fill_blank" ? a.text.trim().length > 0 : a.selected.length > 0);
                  return (
                    <span
                      key={item.reviewItemId}
                      className={"dot " + (i === index ? "dot-current" : done ? "dot-done" : "")}
                    />
                  );
                })}
              </div>
              <span className="badge badge-soft">{TYPE_LABEL[q.type]}</span>
            </div>

            <div className="review-meta">
              <span className="badge badge-soft">{q.unitTitle}</span>
              {q.knowledgePoints.length > 0 && (
                <span className="muted small">知识点：{q.knowledgePoints.join("、")}</span>
              )}
            </div>

            <div className="quiz-prompt review-prompt">
              <RichBody text={q.prompt} />
            </div>

            {q.type === "fill_blank" ? (
              <input
                className="input quiz-blank"
                placeholder="在这里输入答案"
                value={draft.text}
                onChange={(e) => setDraft({ text: e.target.value })}
                onKeyDown={(e) => {
                  if (e.key === "Enter" && !isLast) setIndex(index + 1);
                  if (e.key === "Enter" && isLast) void submit();
                }}
              />
            ) : (
              <div className="quiz-options">
                {q.options.map((opt) => {
                  const active = draft.selected.includes(opt.id);
                  return (
                    <button
                      key={opt.id}
                      type="button"
                      className={"option " + (active ? "option-active" : "")}
                      onClick={() => toggleOption(opt.id)}
                    >
                      <span className={"option-mark " + (q.type === "multiple_choice" ? "square" : "")}>
                        {active ? "✓" : opt.id}
                      </span>
                      <span className="option-text">{opt.text}</span>
                    </button>
                  );
                })}
              </div>
            )}

            {submitError && <div className="alert alert-error">{submitError}</div>}
            {isLast && unanswered > 0 && (
              <p className="muted small review-hint">还有 {unanswered} 题未作答，全部作答后即可提交。</p>
            )}

            <div className="quiz-actions review-actions">
              <button
                type="button"
                className="btn btn-ghost"
                disabled={index === 0}
                onClick={() => setIndex((i) => Math.max(0, i - 1))}
              >
                ← 上一题
              </button>
              {isLast ? (
                <button
                  type="button"
                  className="btn btn-primary"
                  disabled={submitting || unanswered > 0}
                  onClick={() => void submit()}
                >
                  {submitting ? "判分中…" : "提交答案"}
                </button>
              ) : (
                <button type="button" className="btn btn-primary" onClick={() => setIndex((i) => i + 1)}>
                  下一题 →
                </button>
              )}
            </div>
          </div>
        </>
      )}
    </section>
  );
}
