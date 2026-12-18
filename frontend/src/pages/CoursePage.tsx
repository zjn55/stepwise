import { useEffect, useState } from "react";
import { Link, useLocation, useNavigate, useParams } from "react-router-dom";
import { getCourse } from "../api/client";
import type { Course, CourseProgress, UnitStatus } from "../api/types";
import "./learning.css";

const STATUS_LABEL: Record<UnitStatus, string> = {
  not_started: "未开始",
  in_progress: "进行中",
  completed: "已踏稳",
};

export default function CoursePage() {
  const { courseId = "" } = useParams();
  const navigate = useNavigate();
  const location = useLocation();
  const [course, setCourse] = useState<Course | null>(null);
  const [error, setError] = useState("");
  const [reload, setReload] = useState(0);

  useEffect(() => {
    let active = true;
    getCourse(courseId)
      .then((value) => { if (active) setCourse(value); })
      .catch((cause: unknown) => {
        if (active) setError(cause instanceof Error ? cause.message : "课程读取失败");
      });
    return () => { active = false; };
  }, [courseId, reload]);

  const notice = (location.state as { completionNotice?: string } | null)?.completionNotice;

  return (
    <div className="learning-page">
      <div className="learning-path">
        <Link to={course ? `/projects/${course.projectId}` : "/"} className="page-back">
          {course ? "← 返回技能树" : "← 返回首页"}
        </Link>
      </div>
      <header className="learning-heading">
        <p className="learning-label">课程目录</p>
        <h1 className="learning-title">{course?.skillName ?? "我的课程"}</h1>
      </header>

      {error && (
        <div className="status-message status-message--error flex flex-wrap items-center justify-between gap-3" role="alert" data-testid="error-banner">
          <p>{error}</p>
          <button className="btn-ghost text-sm" type="button" onClick={() => { setError(""); setReload((value) => value + 1); }}>重新加载</button>
        </div>
      )}
      {!course && !error && <p className="status-message" role="status">正在加载课程目录…</p>}
      {course && (
        <>
          {notice && <p className="status-message mb-5" role="status">{notice}</p>}
          <div className="course-spread">
            <aside className="course-aside">
              <CourseProgressCard progress={course.progress} />
            </aside>
            <section className="min-w-0" aria-labelledby="course-units">
              <h2 id="course-units" className="learning-index-title">学习单元</h2>
              {course.units.length === 0 && <p className="status-message">尚未起级</p>}
              <ol className="course-units">
                {course.units.map((unit) => {
                  const current = course.progress.currentUnitId === unit.unitId;
                  const finished = unit.status === "completed";
                  const locked = !finished && !current;
                  return (
                    <li
                      key={unit.unitId}
                      data-testid="unit-item"
                      aria-current={current ? "step" : undefined}
                      className="course-unit"
                      data-state={current ? "current" : finished ? "complete" : "locked"}
                    >
                      <div className="course-unit-order">第 <span>{unit.order}</span> 级</div>
                      <div className="course-unit-copy">
                        <p className={finished ? "seal" : "course-unit-state"}>
                          {locked ? "待解锁" : current && unit.status === "not_started" ? "可以开始" : STATUS_LABEL[unit.status]}
                        </p>
                        <h3>{unit.title}</h3>
                        {unit.learningObjectives.length > 0 && (
                          <p>{unit.learningObjectives.join(" · ")}</p>
                        )}
                        <p className="course-unit-time">
                          约 {unit.estimatedMinutes} 分钟
                          {unit.bestScore !== null && ` · 最好成绩 ${unit.bestScore} 分`}
                        </p>
                      </div>
                      <button
                        type="button"
                        className={current ? "btn course-unit-action" : "learning-link course-unit-action"}
                        disabled={locked}
                        onClick={() => navigate(`/courses/${courseId}/units/${unit.unitId}`, { state: { unitOrder: unit.order } })}
                      >
                        {finished ? "再学一遍" : locked ? "尚未解锁" : unit.status === "in_progress" ? "继续学习" : "进入本级"}
                        {!locked && <span aria-hidden="true">→</span>}
                      </button>
                    </li>
                  );
                })}
              </ol>
            </section>
          </div>
        </>
      )}
    </div>
  );
}

function CourseProgressCard({ progress }: { progress: CourseProgress }) {
  const { totalUnits, completedUnits, percent, currentUnitId } = progress;
  return (
    <section className="learning-cover course-progress" aria-labelledby="course-progress">
      <h2 id="course-progress" className="learning-label">学习进度</h2>
      <p className="progress-number">{percent}<span>%</span></p>
      <div className="progress-track" role="progressbar" aria-label="课程完成百分比" aria-valuemin={0} aria-valuemax={100} aria-valuenow={percent}>
        <div className="progress-fill" style={{ width: `${percent}%` }} />
      </div>
      <p className="progress-summary">已踏稳 {completedUnits} 级 / 共 {totalUnits} 级</p>
      {totalUnits > 0 && currentUnitId === null && (
        <p className="progress-finish">
          <span>登顶</span> 这一科结业了
        </p>
      )}
    </section>
  );
}
