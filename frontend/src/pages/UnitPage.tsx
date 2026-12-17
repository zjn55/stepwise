import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { ApiError, completeComponent, completeUnit, getLesson, submitAttempt } from "../api/client";
import type { Answer, AttemptResult, Component, Lesson, Question } from "../api/types";

type Draft = Record<string, Answer>;

export default function UnitPage() {
  const { courseId = "", unitId = "" } = useParams();
  const nav = useNavigate();
  const [lesson, setLesson] = useState<Lesson | null>(null);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const [draft, setDraft] = useState<Draft>({});
  const [result, setResult] = useState<AttemptResult | null>(null);
  const [done, setDone] = useState<string>("");

  useEffect(() => {
    getLesson(courseId, unitId)
      .then((l) => {
        setLesson(l);
        const init: Draft = {};
        for (const c of l.components) {
          for (const q of c.questions ?? []) init[q.questionId] = { questionId: q.questionId, selectedOptionIds: [], text: "" };
        }
        setDraft(init);
      })
      .catch((e) => setErr(e.message));
  }, [courseId, unitId]);

  async function readComponent(comp: Component) {
    if (busy) return;
    setBusy(true);
    try {
      await completeComponent(courseId, unitId, comp.componentId);
      setLesson((prev) =>
        prev ? { ...prev, components: prev.components.map((c) => (c.componentId === comp.componentId ? { ...c, state: "completed" } : c)) } : prev,
      );
    } catch (e) {
      setErr(e instanceof Error ? e.message : "标记失败");
    } finally {
      setBusy(false);
    }
  }

  async function send() {
    if (busy) return;
    setBusy(true);
    setErr("");
    try {
      setResult(await submitAttempt(courseId, unitId, Object.values(draft)));
    } catch (e) {
      setErr(e instanceof Error ? e.message : "交卷失败");
    } finally {
      setBusy(false);
    }
  }

  async function advance() {
    if (busy) return;
    setBusy(true);
    setErr("");
    try {
      const r = await completeUnit(courseId, unitId);
      setDone(r.skillCompleted ? "这一科结业了。" : "踏上去了，下一级已解锁。");
      setTimeout(() => nav(`/courses/${courseId}`), 900);
    } catch (e) {
      if (e instanceof ApiError && e.code === "COURSE_STATE_INVALID") setErr(e.message);
      else setErr(e instanceof Error ? e.message : "还不能前进");
    } finally {
      setBusy(false);
    }
  }

  if (err && !lesson) return <p className="text-sm text-seal">{err}</p>;
  if (!lesson) return <p className="text-sm text-ink/50">正在铺这一级…</p>;

  const quiz = lesson.components.find((c) => c.type === "quiz");
  const pendingRequired = lesson.components.some(
    (c) => c.required && c.type !== "quiz" && c.state !== "completed",
  );

  return (
    <div className="space-y-5">
      <section>
        <p className="text-sm text-ink/50">单元 · 第 {lesson.unitId.replace(/\D/g, "")} 级</p>
        <h1 className="text-xl font-serif">{lesson.unitTitle}</h1>
      </section>

      {err && <p className="text-sm text-seal">{err}</p>}

      {lesson.components.map((comp) => (
        <article key={comp.componentId} className={`card space-y-3 ${comp.state === "completed" ? "opacity-70" : ""}`}>
          <header className="flex items-center justify-between">
            <h2 className="font-serif text-lg">{comp.title}</h2>
            <span className="text-xs text-ink/40">
              {comp.type === "lesson" ? "讲解" : comp.type === "example" ? "示例" : `小试 · ${comp.passScore} 分及格`}
            </span>
          </header>

          {comp.body && <pre className="whitespace-pre-wrap break-words font-sans text-sm leading-6 text-ink/80">{comp.body}</pre>}

          {comp.type !== "quiz" && (
            <button className="btn-ghost text-sm" disabled={busy || comp.state === "completed"} onClick={() => readComponent(comp)}>
              {comp.state === "completed" ? "已读完" : "读完了，下一张"}
            </button>
          )}

          {comp.type === "quiz" &&
            (comp.questions ?? []).map((q) => (
              <QuestionBlock
                key={q.questionId}
                q={q}
                draft={draft[q.questionId]}
                result={result?.results.find((r) => r.questionId === q.questionId) ?? null}
                onChange={(a) => setDraft((prev) => ({ ...prev, [q.questionId]: a }))}
              />
            ))}
        </article>
      ))}

      {!result && (
        <div className="flex items-center gap-3">
          <button data-testid="quiz-submit" className="btn" disabled={busy || !quiz} onClick={send}>
            {busy ? "判分中…" : "交卷"}
          </button>
          {pendingRequired && <span className="text-xs text-ink/50">讲解和示例还没读完，但可以先考。</span>}
        </div>
      )}

      {result && (
        <div className="card space-y-3">
          <p className="text-sm">
            得分 <strong data-testid="quiz-score">{result.score}</strong> / 100（及格 {result.passScore}）
            {result.passed ? <span className="seal ml-2">过了</span> : <span className="ml-2 text-seal">没过，回原文再看一遍</span>}
          </p>
          <ul className="space-y-2 text-sm">
            {result.results.map((r) => (
              <li key={r.questionId} className={r.correct ? "text-step" : "text-seal"}>
                {r.questionId}：{r.correct ? "对" : `错，正确答案 ${r.correctAnswer.join(" / ")}`} —— {r.explanation}
              </li>
            ))}
          </ul>
          <div className="flex gap-3">
            {!result.passed && (
              <button className="btn-ghost" disabled={busy} onClick={() => setResult(null)}>
                再考一次
              </button>
            )}
            {result.passed && (
              <button className="btn" disabled={busy || pendingRequired || Boolean(done)} onClick={advance}>
                踏下一级
              </button>
            )}
            <button className="btn-ghost" onClick={() => nav(`/courses/${courseId}`)}>
              回目录
            </button>
          </div>
          {done && <p className="seal">{done}</p>}
        </div>
      )}
    </div>
  );
}

function QuestionBlock({
  q, draft, result, onChange,
}: {
  q: Question;
  draft: Answer | undefined;
  result: { correct: boolean; correctAnswer: string[]; explanation: string } | null;
  onChange: (a: Answer) => void;
}) {
  const cur = draft ?? { questionId: q.questionId, selectedOptionIds: [], text: "" };

  if (q.type === "fill_blank") {
    return (
      <div className="space-y-2 border-t border-line pt-3">
        <p className="text-sm">{q.prompt}</p>
        <input
          className="field max-w-xs"
          value={cur.text}
          placeholder="填答案"
          onChange={(e) => onChange({ ...cur, text: e.target.value })}
        />
        {result && !result.correct && <p className="text-xs text-seal">参考答案：{result.correctAnswer.join(" / ")}</p>}
      </div>
    );
  }

  const multi = q.type === "multiple_choice";
  const toggle = (id: string) => {
    const set = new Set(cur.selectedOptionIds);
    if (multi) {
      if (set.has(id)) set.delete(id);
      else set.add(id);
    } else {
      set.clear();
      set.add(id);
    }
    onChange({ ...cur, selectedOptionIds: [...set] });
  };

  return (
    <div className="space-y-2 border-t border-line pt-3">
      <p className="text-sm">
        {q.prompt} <span className="text-xs text-ink/40">（{multi ? "多选" : "单选"}）</span>
      </p>
      <ul className="space-y-1">
        {q.options.map((o) => {
          const picked = cur.selectedOptionIds.includes(o.id);
          return (
            <li key={o.id}>
              <label className={`flex cursor-pointer items-center gap-2 rounded px-2 py-1 text-sm ${picked ? "bg-step/10" : ""}`}>
                <input type={multi ? "checkbox" : "radio"} checked={picked} onChange={() => toggle(o.id)} />
                <span>
                  {o.id}. {o.text}
                </span>
              </label>
            </li>
          );
        })}
      </ul>
      {result && !result.correct && <p className="text-xs text-seal">正确答案：{result.correctAnswer.join(" / ")}</p>}
    </div>
  );
}
