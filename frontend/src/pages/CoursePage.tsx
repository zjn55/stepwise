import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { getCourse } from "../api/client";
import type { Course } from "../api/types";

const STATUS_LABEL: Record<string, string> = {
  not_started: "未开始",
  in_progress: "进行中",
  completed: "已踏稳",
};

export default function CoursePage() {
  const { courseId = "" } = useParams();
  const nav = useNavigate();
  const [course, setCourse] = useState<Course | null>(null);
  const [err, setErr] = useState("");

  useEffect(() => {
    getCourse(courseId).then(setCourse).catch((e) => setErr(e.message));
  }, [courseId]);

  if (err) return <p className="text-sm text-seal">{err}</p>;
  if (!course) return <p className="text-sm text-ink/50">正在读课程…</p>;

  const { progress } = course;

  return (
    <div className="space-y-6">
      <section className="space-y-2">
        <p className="text-sm text-ink/50">技能</p>
        <h1 className="text-xl font-serif">{course.skillName}</h1>
        <div className="flex items-center gap-3">
          <div className="h-2 w-64 overflow-hidden rounded-full bg-line">
            <div className="h-full bg-step" style={{ width: `${progress.percent}%` }} />
          </div>
          <span className="text-xs text-ink/60">
            {progress.completedUnits}/{progress.totalUnits} 级 · {progress.percent}%
          </span>
        </div>
      </section>

      <ol className="space-y-3">
        {course.units.map((unit) => {
          const locked = unit.status !== "completed" && progress.currentUnitId !== unit.unitId;
          return (
            <li
              key={unit.unitId}
              data-testid="unit-item"
              className={`card flex items-center justify-between gap-4 ${locked ? "opacity-60" : ""}`}
            >
              <div>
                <p className="font-medium">
                  第 {unit.order} 级 · {unit.title}
                </p>
                <p className="mt-1 text-xs text-ink/60">{unit.learningObjectives.join(" · ")}</p>
                <p className="mt-1 text-xs text-ink/40">
                  约 {unit.estimatedMinutes} 分钟
                  {unit.bestScore !== null && ` · 最好成绩 ${unit.bestScore}`}
                </p>
              </div>
              <div className="flex shrink-0 items-center gap-3">
                <span className={unit.status === "completed" ? "seal" : "text-xs text-ink/50"}>
                  {STATUS_LABEL[unit.status]}
                </span>
                <button
                  className="btn px-3 py-1 text-sm"
                  disabled={locked}
                  onClick={() => nav(`/courses/${courseId}/units/${unit.unitId}`)}
                >
                  {unit.status === "completed" ? "再走一遍" : "踏这一级"}
                </button>
              </div>
            </li>
          );
        })}
      </ol>

      {progress.currentUnitId === null && (
        <p className="seal">这一科结业了，回技能树挑下一个。</p>
      )}
    </div>
  );
}
