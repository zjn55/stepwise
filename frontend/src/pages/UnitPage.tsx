import { useEffect, useRef, useState } from "react";
import { Link, useLocation, useNavigate, useParams } from "react-router-dom";
import { completeComponent, completeUnit, getCourse, getLesson, submitAttempt } from "../api/client";
import type { Answer, AttemptResult, Component, Lesson } from "../api/types";
import ExampleView from "../components/learning/ExampleView";
import LessonView from "../components/learning/LessonView";
import QuizView from "../components/learning/QuizView";
import "./learning.css";

const COMPONENT_LABELS = {
  lesson: "讲解",
  example: "示例",
  quiz: "小试",
};

function sectionId(componentId: string) {
  return `learning-${componentId}`;
}

function focusSection(id: string) {
  requestAnimationFrame(() => {
    const target = document.getElementById(id);
    if (!target) return;
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    target.focus({ preventScroll: true });
    target.scrollIntoView({ block: "start", behavior: reduced ? "instant" : "smooth" });
  });
}

export default function UnitPage() {
  const { courseId = "", unitId = "" } = useParams();
  const navigate = useNavigate();
  const location = useLocation();
  const [lesson, setLesson] = useState<Lesson | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState("");
  const [reload, setReload] = useState(0);
  const [draft, setDraft] = useState<Record<string, Answer>>({});
  const [result, setResult] = useState<AttemptResult | null>(null);
  const [loadedOrder, setLoadedOrder] = useState<number>();
  const mounted = useRef(true);
  const lessonRequest = useRef<{ key: string; promise: Promise<Lesson> } | null>(null);
  const routeOrder = (location.state as { unitOrder?: number } | null)?.unitOrder;

  useEffect(() => {
    mounted.current = true;
    return () => { mounted.current = false; };
  }, []);

  useEffect(() => {
    let active = true;
    const key = JSON.stringify([courseId, unitId, reload]);
    if (lessonRequest.current?.key !== key) {
      lessonRequest.current = { key, promise: getLesson(courseId, unitId) };
    }
    lessonRequest.current.promise
      .then((value) => { if (active) setLesson(value); })
      .catch((cause: unknown) => {
        if (active) setError(cause instanceof Error ? cause.message : "学习内容读取失败");
      });
    return () => { active = false; };
  }, [courseId, unitId, reload]);

  useEffect(() => {
    if (routeOrder !== undefined) return;
    let active = true;
    getCourse(courseId).then(
      (course) => { if (active) setLoadedOrder(course.units.find((unit) => unit.unitId === unitId)?.order); },
      () => { /* The lesson can still be displayed if its directory is unavailable. */ },
    );
    return () => { active = false; };
  }, [courseId, unitId, routeOrder]);

  async function readComponent(component: Component) {
    if (busy) return;
    setBusy(component.componentId);
    setError("");
    try {
      const response = await completeComponent(courseId, unitId, component.componentId);
      setLesson((previous) => previous && {
        ...previous,
        components: previous.components.map((item) =>
          item.componentId === component.componentId ? { ...item, state: response.state } : item),
      });
      if (mounted.current) focusSection(sectionId(response.currentComponentId ?? component.componentId));
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "保存学习进度失败");
    } finally {
      setBusy("");
    }
  }

  async function send(quiz: Component) {
    if (busy) return;
    setBusy("submit");
    setError("");
    try {
      const questions = quiz.questions ?? [];
      const answers = questions.map(({ questionId }) => draft[questionId] ?? { questionId, selectedOptionIds: [], text: "" });
      const response = await submitAttempt(courseId, unitId, answers);
      setResult(response);
      if (response.passed) {
        setLesson((previous) => previous && {
          ...previous,
          components: previous.components.map((item) =>
            item.componentId === quiz.componentId ? { ...item, state: "completed" } : item),
        });
      }
      if (mounted.current) focusSection("attempt-outcome");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "交卷失败");
      if (mounted.current) focusSection("unit-error");
    } finally {
      setBusy("");
    }
  }

  async function advance() {
    if (busy) return;
    setBusy("advance");
    setError("");
    try {
      const response = await completeUnit(courseId, unitId);
      if (!mounted.current) return;
      if (response.nextUnitId) {
        navigate(`/courses/${courseId}/units/${response.nextUnitId}`, { replace: true });
      } else {
        navigate(`/courses/${courseId}`, { replace: true, state: {
          completionNotice: response.skillCompleted ? "这一科结业了。" : "已完成本级，下一级已解锁。",
        } });
      }
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "还不能进入下一级");
      if (mounted.current) focusSection("unit-error");
    } finally {
      setBusy("");
    }
  }

  const components = lesson?.components ?? [];
  const quiz = components.find((component) => component.type === "quiz");
  const pendingRequired = components.some((component) =>
    component.required && component.type !== "quiz" && component.state !== "completed");
  const canAdvance = result?.passed ?? (quiz?.state === "completed");
  const order = routeOrder ?? loadedOrder;

  function retryQuiz() {
    if (quiz) focusSection(sectionId(quiz.componentId));
    setResult(null);
    setError("");
  }

  return (
    <div className="learning-page reading-page">
      <div className="learning-path">
        <Link to={`/courses/${courseId}`} className="page-back">← 返回课程目录</Link>
      </div>
      <header className="learning-heading">
        <p className="learning-label">{order === undefined ? "学习单元" : `第 ${order} 级`}</p>
        <h1 className="learning-title">{lesson?.unitTitle ?? "学习单元"}</h1>
      </header>

      {error && (
        <div id="unit-error" tabIndex={-1} className="status-message status-message--error mb-5 flex scroll-mt-24 flex-wrap items-center justify-between gap-3" role="alert" data-testid="error-banner">
          <p>{error}</p>
          {!lesson && <button className="btn-ghost text-sm" type="button" onClick={() => { setError(""); setReload((value) => value + 1); }}>重新加载</button>}
        </div>
      )}
      {!lesson && !error && <p className="status-message" role="status">正在加载学习内容…</p>}
      {lesson && (
        <div className="reading-spread">
          <aside className="reading-aside">
            <LessonOutline components={components} />
          </aside>
          <div className="reading-content">
            {components.map((component) => {
              const label = COMPONENT_LABELS[component.type];
              const headingId = `${sectionId(component.componentId)}-title`;
              const readingProps = {
                component,
                disabled: Boolean(busy),
                saving: busy === component.componentId,
                onComplete: () => readComponent(component),
              };

              return (
                <article
                  id={sectionId(component.componentId)}
                  key={component.componentId}
                  tabIndex={-1}
                  aria-labelledby={headingId}
                  className="reading-article"
                  data-component={component.type}
                >
                  <header className="reading-heading">
                    <p className="learning-label">
                      {label ?? "学习内容"}
                      {component.type === "quiz" && component.passScore !== null && ` · ${component.passScore} 分及格`}
                    </p>
                    <h2 id={headingId}>{component.title}</h2>
                  </header>
                  {component.type === "lesson" && <LessonView {...readingProps} />}
                  {component.type === "example" && <ExampleView {...readingProps} />}
                  {component.type === "quiz" && (
                    <>
                      <QuizView component={component} draft={draft} result={result} onChange={(value) => setDraft((previous) => ({ ...previous, [value.questionId]: value }))} />
                      {!result && (
                        <div className="reading-actions">
                          <button type="button" data-testid="quiz-submit" className="btn" disabled={Boolean(busy)} onClick={() => send(component)}>
                            {busy === "submit" ? "正在判分…" : "交卷"}
                          </button>
                          {pendingRequired && <p className="text-sm text-ink/65">可以先答题，读完必学内容后再进入下一级。</p>}
                        </div>
                      )}
                    </>
                  )}
                  {!label && <p className="text-sm text-ink/65">暂不支持该组件。</p>}
                </article>
              );
            })}

            {(result || canAdvance) && (
              <section id="attempt-outcome" tabIndex={-1} className="reading-result sheet-enter" aria-labelledby="attempt-heading">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <h2 id="attempt-heading" className="learning-label">小试结果</h2>
                    {result ? (
                      <p className="mt-1 font-serif text-4xl tabular-nums leading-tight">
                        <strong data-testid="quiz-score" className="font-normal">{result.score}</strong><span className="ml-2 text-lg text-ink/65">/ 100</span>
                      </p>
                    ) : <p className="mt-2 font-serif text-2xl">小试已通过</p>}
                  </div>
                  {result?.passed && <span className="seal">已通过</span>}
                </div>
                {result && <p className="text-sm text-ink/70">及格线 {result.passScore} 分</p>}
                {result && !result.passed && <p className="text-sm text-seal" data-testid="quiz-fail">没过，回原文再看一遍。</p>}
                {canAdvance && pendingRequired && <p className="text-sm text-ink/70">读完本级的必学内容后，就能进入下一级。</p>}
                <div className="reading-actions">
                  {canAdvance && (
                    <button type="button" data-testid="unit-advance" className="btn" disabled={Boolean(busy) || pendingRequired} onClick={advance}>
                      {busy === "advance" ? "正在保存…" : "踏下一级"}
                      {busy !== "advance" && <span aria-hidden="true">→</span>}
                    </button>
                  )}
                  {result && !result.passed && quiz?.allowRetry !== false && (
                    <button type="button" data-testid="quiz-retry" className="btn" disabled={Boolean(busy)} onClick={retryQuiz}>再考一次</button>
                  )}
                  <Link to={`/courses/${courseId}`} className="btn-ghost">返回目录</Link>
                </div>
              </section>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

function LessonOutline({ components }: { components: Component[] }) {
  const finished = components.filter((component) => component.state === "completed").length;
  const nextId = components.find((component) => component.state !== "completed")?.componentId;
  return (
    <nav className="reading-outline" aria-label="本级内容">
      <div className="reading-outline-heading">
        <h2>本级内容</h2>
        <p>{finished} / {components.length} 项完成</p>
      </div>
      <ol>
        {components.map((component) => (
          <li key={component.componentId} className="min-w-0">
            <a
              href={`#${sectionId(component.componentId)}`}
              className="reading-outline-link"
              aria-current={component.componentId === nextId ? "step" : undefined}
              onClick={(event) => { event.preventDefault(); focusSection(sectionId(component.componentId)); }}
            >
              <span aria-hidden="true" className="reading-outline-dot" data-complete={component.state === "completed"}>
                {component.state === "completed" ? "✓" : ""}
              </span>
              <span className="min-w-0 break-words">{COMPONENT_LABELS[component.type] ?? component.title}</span>
            </a>
          </li>
        ))}
      </ol>
    </nav>
  );
}
