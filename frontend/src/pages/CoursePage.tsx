import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { ApiError, completeComponent, completeUnit, getCourse, getLesson } from "../api/client";
import { markSkillCompleted, recordCourseVisit } from "../api/history";
import type { AttemptResult, Component, Course, Lesson } from "../api/types";
import { rememberStart } from "../components/Hiker";
import RichBody from "../components/RichBody";
import QuizFlow from "../components/QuizFlow";

const TYPE_LABEL: Record<string, string> = {
  lesson: "讲解",
  example: "示例",
  quiz: "测验",
};

function errText(e: unknown, fallback: string): string {
  if (e instanceof ApiError) return e.message;
  if (e instanceof Error) return e.message;
  return fallback;
}

export default function CoursePage() {
  const { courseId = "", unitId: paramUnitId } = useParams();
  const nav = useNavigate();

  const [course, setCourse] = useState<Course | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadErr, setLoadErr] = useState("");

  const [selectedUnitId, setSelectedUnitId] = useState<string | null>(null);
  const [lesson, setLesson] = useState<Lesson | null>(null);
  const [lessonLoading, setLessonLoading] = useState(false);
  const [lessonErr, setLessonErr] = useState("");
  const [pageIndex, setPageIndex] = useState(0);

  const [pageBusy, setPageBusy] = useState(false);
  const [actionErr, setActionErr] = useState("");
  const [lockedNotice, setLockedNotice] = useState("");
  const [finishing, setFinishing] = useState(false);
  const [earned, setEarned] = useState<string[]>([]);
  const [finishedMsg, setFinishedMsg] = useState("");
  const [reloadTick, setReloadTick] = useState(0);
  const readPromisesRef = useRef<Map<string, Promise<void>>>(new Map());

  const loadCourse = useCallback(async () => {
    setLoading(true);
    setLoadErr("");
    try {
      const c = await getCourse(courseId);
      rememberStart(c);
      setCourse(c);
      if (c.progress.totalUnits > 0 && c.progress.completedUnits >= c.progress.totalUnits) {
        markSkillCompleted(c.projectId, c.skillId);
      }
      recordCourseVisit({
        courseId: c.id,
        projectId: c.projectId,
        skillId: c.skillId,
        skillName: c.skillName,
        jobTitle: "",
      });
      const validParam = paramUnitId && c.units.some(
        (u) => u.unitId === paramUnitId && (u.status === "completed" || u.unitId === c.progress.currentUnitId),
      );
      setSelectedUnitId((prev) => {
        if (validParam) return paramUnitId!;
        if (prev && c.units.some((u) => u.unitId === prev)) return prev;
        return c.progress.currentUnitId ?? c.units[0]?.unitId ?? null;
      });
    } catch (e) {
      setLoadErr(errText(e, "加载课程失败"));
    } finally {
      setLoading(false);
    }
  }, [courseId, paramUnitId]);

  useEffect(() => {
    loadCourse();
  }, [loadCourse]);

  // 加载当前选中单元的学习文档
  useEffect(() => {
    if (!selectedUnitId) return;
    let alive = true;
    setLessonLoading(true);
    setLessonErr("");
    setActionErr("");
    setFinishedMsg("");
    getLesson(courseId, selectedUnitId)
      .then((l) => {
        if (!alive) return;
        setLesson(l);
        const firstUndone = l.components.findIndex((c) => c.state !== "completed");
        setPageIndex(firstUndone >= 0 ? firstUndone : 0);
      })
      .catch((e) => {
        if (!alive) return;
        setLesson(null);
        setLessonErr(errText(e, "生成/读取学习内容失败"));
      })
      .finally(() => {
        if (alive) setLessonLoading(false);
      });
    return () => {
      alive = false;
    };
  }, [courseId, selectedUnitId, reloadTick]);

  const currentUnit = useMemo(
    () => course?.units.find((u) => u.unitId === selectedUnitId) ?? null,
    [course, selectedUnitId],
  );
  const components = lesson?.components ?? [];
  const currentComp: Component | null = components[pageIndex] ?? null;

  // 当前页一旦展示出来（包括点击顶部页签直接跳步），就自动记为已读，不需要点“下一张”
  useEffect(() => {
    if (!selectedUnitId || !currentComp) return;
    if (currentComp.type === "quiz") return;
    if (currentComp.state === "completed") return;
    void markComponentRead(currentComp).catch(() => {});
  }, [selectedUnitId, currentComp?.componentId, currentComp?.state]);

  function isUnlocked(unitId: string): boolean {
    if (!course) return false;
    const u = course.units.find((x) => x.unitId === unitId);
    if (!u) return false;
    return u.status === "completed" || u.unitId === course.progress.currentUnitId;
  }

  function selectUnit(uid: string) {
    if (!isUnlocked(uid) || pageBusy || finishing) return;
    setLockedNotice("");
    if (uid === selectedUnitId) return;
    setSelectedUnitId(uid);
    setLesson(null);
    setPageIndex(0);
    nav(`/courses/${courseId}/units/${uid}`, { replace: true });
  }

  /** 把某个讲解/示例页标记为已读（同一页并发调用会复用同一个请求）。 */
  function markComponentRead(comp: Component): Promise<void> {
    if (!selectedUnitId) return Promise.resolve();
    if (comp.type === "quiz" || comp.state === "completed") return Promise.resolve();
    const key = `${selectedUnitId}:${comp.componentId}`;
    const existing = readPromisesRef.current.get(key);
    if (existing) return existing;
    const unitId = selectedUnitId;
    const req = (async () => {
      await completeComponent(courseId, unitId, comp.componentId);
      setLesson((prev) =>
        prev?.unitId === unitId
          ? {
              ...prev,
              components: prev.components.map((c) =>
                c.componentId === comp.componentId ? { ...c, state: "completed" } : c,
              ),
            }
          : prev,
      );
      setCourse((prev) =>
        prev
          ? {
              ...prev,
              units: prev.units.map((u) =>
                u.unitId === unitId && u.status === "not_started" ? { ...u, status: "in_progress" } : u,
              ),
            }
          : prev,
      );
    })();
    readPromisesRef.current.set(key, req);
    return req.catch((e) => {
      readPromisesRef.current.delete(key);
      throw e;
    });
  }

  async function markReadAndNext(comp: Component) {
    if (!selectedUnitId || pageBusy) return;
    setPageBusy(true);
    setActionErr("");
    try {
      await markComponentRead(comp);
      if (pageIndex < components.length - 1) setPageIndex(pageIndex + 1);
    } catch (e) {
      setActionErr(errText(e, "记录已读失败，请重试"));
    } finally {
      setPageBusy(false);
    }
  }

  /** 通过小测即视为通过本单元：自动补齐必学组件的完成状态并完成单元，不需要用户再点结算。 */
  async function handleQuizPassed(_res: AttemptResult) {
    if (!currentComp || !selectedUnitId || !course) return;
    setLesson((prev) =>
      prev
        ? {
            ...prev,
            components: prev.components.map((c) =>
              c.componentId === currentComp.componentId ? { ...c, state: "completed" } : c,
            ),
          }
        : prev,
    );
    setCourse((prev) =>
      prev
        ? {
            ...prev,
            units: prev.units.map((u) =>
              u.unitId === selectedUnitId && u.status === "not_started" ? { ...u, status: "in_progress" } : u,
            ),
          }
        : prev,
    );

    const alreadyCompleted = course.units.find((u) => u.unitId === selectedUnitId)?.status === "completed";
    if (alreadyCompleted) {
      setFinishedMsg("小测已通过，本单元已踏稳。");
      return;
    }

    setFinishing(true);
    setActionErr("");
    try {
      // 后端要求必学组件完成后才能结算；这里按“通过测试即通过单元”的标准自动补齐
      for (const c of lesson?.components ?? []) {
        if (c.type !== "quiz" && c.state !== "completed") {
          await completeComponent(courseId, selectedUnitId, c.componentId);
        }
      }
      setLesson((prev) =>
        prev
          ? {
              ...prev,
              components: prev.components.map((c) => ({ ...c, state: "completed" })),
            }
          : prev,
      );
      const res = await completeUnit(courseId, selectedUnitId);
      setEarned(res.unlockedTitles ?? []);
      if (res.skillCompleted) {
        markSkillCompleted(course.projectId, course.skillId);
      }
      const refreshed = await getCourse(courseId);
      setCourse(refreshed);
      setFinishedMsg(
        res.skillCompleted
          ? "测验通过，本级已踏稳！这门技能已全部学完，可以返回技能树学习下一项。"
          : "测验通过，本级已踏稳！可以前往下一级。",
      );
    } catch (e) {
      setActionErr(errText(e, "测验已通过，但自动完成本级失败，请点击下方按钮重试"));
    } finally {
      setFinishing(false);
    }
  }

  async function finishUnit() {
    if (!selectedUnitId || finishing || !course) return;
    setFinishing(true);
    setActionErr("");
    try {
      const res = await completeUnit(courseId, selectedUnitId);
      setEarned(res.unlockedTitles ?? []);
      if (res.skillCompleted) {
        markSkillCompleted(course.projectId, course.skillId);
      }
      const refreshed = await getCourse(courseId);
      setCourse(refreshed);
      if (res.nextUnitId) {
        setFinishedMsg(`本级已踏稳！已为你打开下一级。`);
        setSelectedUnitId(res.nextUnitId);
        setLesson(null);
        setPageIndex(0);
        nav(`/courses/${courseId}/units/${res.nextUnitId}`, { replace: true });
      } else {
        setFinishedMsg(res.skillCompleted ? "整门技能已全部学完并踏稳，可以返回技能树学习下一项技能。" : "本单元已完成！");
        setReloadTick((x) => x + 1);
      }
    } catch (e) {
      setActionErr(errText(e, "完成单元失败，请确认已读完必学内容且测验通过"));
    } finally {
      setFinishing(false);
    }
  }

  if (loading) {
    return (
      <div className="state-card">
        <div className="spinner" />
        <p>正在加载课程…</p>
      </div>
    );
  }

  if (loadErr || !course) {
    return (
      <div className="state-card">
        <h2>加载课程失败</h2>
        <p className="muted">{loadErr || "课程不存在"}</p>
        <div className="row-gap">
          <button type="button" className="btn btn-primary" onClick={loadCourse}>
            重试
          </button>
          <Link className="btn btn-ghost" to="/">
            回首页
          </Link>
        </div>
      </div>
    );
  }

  const percent = course.progress.percent;
  const unitCompleted = currentUnit?.status === "completed";

  return (
    <div className="course-layout">
      {/* 左侧：单元目录 */}
      <aside className="course-sidebar">
        <div className="sidebar-head">
          <div className="sidebar-back">
            <Link to={`/projects/${course.projectId}`} className="back-link">
              ← 返回技能树
            </Link>
            <Link to="/" className="back-link">
              ← 返回首页
            </Link>
          </div>
          <div className="sidebar-skill">
            <span className="eyebrow">课程 · 技能</span>
            <h1>{course.skillName}</h1>
          </div>
          <div className="course-progress">
            <div className="course-progress-row">
              <span>课程进度</span>
              <strong>{percent}%</strong>
            </div>
            <div className="bar">
              <span style={{ width: `${percent}%` }} />
            </div>
            <p className="muted small">
              已踏稳 {course.progress.completedUnits} / {course.progress.totalUnits} 级
            </p>
          </div>
        </div>

        <div className="sidebar-title">单元目录</div>
        {lockedNotice && (
          <div className="unit-lock-banner" role="status" aria-live="polite">
            <strong>这一级还不能进入</strong>
            <span>{lockedNotice}</span>
          </div>
        )}
        <ol className="unit-list">
          {course.units.map((u, i) => {
            const unlocked = isUnlocked(u.unitId);
            const active = u.unitId === selectedUnitId;
            const prevUnit = i > 0 ? course.units[i - 1] : null;
            return (
              <li key={u.unitId}>
                <button
                  type="button"
                  className={
                    "unit-item" +
                    (active ? " active" : "") +
                    (unlocked ? "" : " locked") +
                    (u.status === "completed" ? " done" : "")
                  }
                  title={unlocked ? undefined : "先完成上一级并通过测验后解锁"}
                  data-locked={unlocked ? undefined : "true"}
                  onClick={() => {
                    if (!unlocked) {
                      setLockedNotice(
                        prevUnit
                          ? `需要先学完「第 ${prevUnit.order} 级 · ${prevUnit.title}」并通过测验，才能解锁「第 ${u.order} 级 · ${u.title}」。`
                          : "需要先完成上一级并通过测验，才能解锁这一级。",
                      );
                      return;
                    }
                    selectUnit(u.unitId);
                  }}
                >
                  <span className="unit-index">
                    {u.status === "completed" ? "✓" : i + 1}
                  </span>
                  <span className="unit-info">
                    <span className="unit-name">
                      第 {u.order} 级 · {u.title}
                    </span>
                    <span className="unit-meta">
                      {u.status === "completed"
                        ? `已踏稳${u.bestScore != null ? ` · ${u.bestScore} 分` : ""}`
                        : unlocked
                          ? u.status === "in_progress"
                            ? "学习中"
                            : "可以开始"
                          : "待解锁 · 需先完成上一级并通过测验"}
                      {u.estimatedMinutes ? ` · 约 ${u.estimatedMinutes} 分钟` : ""}
                    </span>
                  </span>
                </button>
              </li>
            );
          })}
        </ol>
      </aside>

      {/* 右侧：学习内容（翻页式） */}
      <section className="course-content">
        {earned.length > 0 && (
          <div role="status" className="alert alert-success">
            <Link to="/history">🏅 解锁成就 · {earned.join("、")}　查看成就 →</Link>
            <button aria-label="关闭成就提示" onClick={() => setEarned([])}>×</button>
          </div>
        )}
        {finishedMsg && (
          <div className="alert alert-success">
            <span>{finishedMsg}</span>
            <Link className="btn btn-small btn-ghost" to="/history">
              查看学习记录
            </Link>
          </div>
        )}

        {!selectedUnitId ? (
          <div className="state-card">
            <p>这门课程还没有单元。</p>
          </div>
        ) : (
          <>
            <div className="content-head">
              <div>
                <span className="eyebrow">
                  第 {currentUnit?.order ?? "?"} 级
                  {unitCompleted && <span className="badge badge-success">已踏稳</span>}
                </span>
                <h2>{currentUnit?.title ?? "学习内容"}</h2>
                {currentUnit && currentUnit.learningObjectives.length > 0 && (
                  <ul className="objective-list">
                    {currentUnit.learningObjectives.map((o, i) => (
                      <li key={i}>{o}</li>
                    ))}
                  </ul>
                )}
              </div>
              <div className="content-head-art" aria-hidden="true">
                <img src="/cloudstep.png" alt="" />
                <span>一步一步，向上生长</span>
              </div>
            </div>

            {lessonLoading && (
              <div className="state-card">
                <div className="spinner" />
                <p>AI 正在准备这一级的学习内容（讲解、示例、小测），通常需要几秒…</p>
              </div>
            )}

            {lessonErr && (
              <div className="state-card">
                <h3>这一级的内容加载失败</h3>
                <p className="muted">{lessonErr}</p>
                <div className="row-gap">
                  <button type="button" className="btn btn-primary" onClick={() => setReloadTick((x) => x + 1)}>
                    重试
                  </button>
                  <button type="button" className="btn btn-ghost" onClick={loadCourse}>
                    刷新课程
                  </button>
                </div>
              </div>
            )}

            {!lessonLoading && !lessonErr && lesson && currentComp && (
              <>
                {/* 顶部页签：显示每个内容块是否读过 */}
                <nav className="pager-tabs" aria-label="本级内容">
                  {components.map((c, i) => (
                    <button
                      key={c.componentId}
                      type="button"
                      className={
                        "pager-tab" +
                        (i === pageIndex ? " active" : "") +
                        (c.state === "completed" ? " done" : "")
                      }
                      onClick={() => setPageIndex(i)}
                    >
                      <span className="pager-tab-index">{c.state === "completed" ? "✓" : i + 1}</span>
                      <span>{TYPE_LABEL[c.type] ?? c.type}</span>
                    </button>
                  ))}
                </nav>

                <article className="page-card" data-testid="learning-card">
                  <header className="page-card-head">
                    <span className="badge badge-soft">
                      {TYPE_LABEL[currentComp.type] ?? currentComp.type} · 第 {pageIndex + 1} / {components.length} 页
                    </span>
                    <h3>{currentComp.title}</h3>
                    {currentComp.state === "completed" && (
                      <span className="badge badge-success">已读完</span>
                    )}
                  </header>

                  {currentComp.type === "quiz" ? (
                    <QuizFlow
                      key={`${selectedUnitId}:${currentComp.componentId}`}
                      courseId={courseId}
                      unitId={selectedUnitId}
                      quiz={currentComp}
                      onPassed={handleQuizPassed}
                    />
                  ) : (
                    <div className="page-body">
                      {currentComp.body ? (
                        <RichBody text={currentComp.body} />
                      ) : (
                        <p className="muted">（本页没有正文）</p>
                      )}
                      {currentComp.resource?.url &&
                        /^https?:\/\//i.test(currentComp.resource.url) && (
                          <aside className="resource-tip" data-testid="lesson-resource">
                            <span className="resource-tip-label">也许对你有帮助？</span>
                            <div className="resource-tip-body">
                              <a
                                className="resource-tip-link"
                                href={currentComp.resource.url}
                                target="_blank"
                                rel="noopener noreferrer"
                              >
                                {currentComp.resource.title?.trim() || currentComp.resource.url}
                              </a>
                              <span className="resource-tip-url">{currentComp.resource.url}</span>
                            </div>
                          </aside>
                        )}
                    </div>
                  )}

                  {actionErr && <div className="alert alert-error">{actionErr}</div>}

                  {/* 翻页按钮 */}
                  <footer className="page-footer">
                    <button
                      type="button"
                      className="btn btn-ghost"
                      disabled={pageIndex === 0 || pageBusy}
                      onClick={() => setPageIndex(pageIndex - 1)}
                    >
                      ← 上一页
                    </button>

                    <span className="page-dots">
                      {components.map((c, i) => (
                        <span
                          key={c.componentId}
                          className={"page-dot" + (i === pageIndex ? " active" : c.state === "completed" ? " done" : "")}
                        />
                      ))}
                    </span>

                    {currentComp.type !== "quiz" ? (
                      pageIndex < components.length - 1 ? (
                        <button
                          type="button"
                          className="btn btn-primary"
                          disabled={pageBusy}
                          onClick={() => markReadAndNext(currentComp)}
                        >
                          {pageBusy ? "记录中…" : "下一张 →"}
                        </button>
                      ) : (
                        <span className="muted">已是最后一张</span>
                      )
                    ) : (
                      <span className="muted">
                        {currentComp.state === "completed" ? "小测已通过" : "答对全部题目即可通过"}
                      </span>
                    )}
                  </footer>
                </article>

                {/* 单元结算 */}
                {currentComp.type === "quiz" && currentComp.state === "completed" && (
                  <div className="finish-bar">
                    {unitCompleted ? (
                      <>
                        <span className="badge badge-success">本单元已踏稳</span>
                        <div className="row-gap">
                          {course.progress.currentUnitId && course.progress.currentUnitId !== selectedUnitId && (
                            <button
                              type="button"
                              className="btn btn-primary"
                              onClick={() => selectUnit(course.progress.currentUnitId!)}
                            >
                              前往下一级 →
                            </button>
                          )}
                          <Link className="btn btn-ghost" to={`/projects/${course.projectId}`}>
                            返回技能树
                          </Link>
                        </div>
                      </>
                    ) : (
                      <>
                        <span className="muted">
                          {finishing ? "测验已通过，正在自动完成本级…" : "测验通过即可踏稳本级。"}
                        </span>
                        <button type="button" className="btn btn-primary" disabled={finishing} onClick={finishUnit}>
                          {finishing ? "结算中…" : "踏稳本级，完成单元 →"}
                        </button>
                      </>
                    )}
                  </div>
                )}
              </>
            )}
          </>
        )}
      </section>
    </div>
  );
}