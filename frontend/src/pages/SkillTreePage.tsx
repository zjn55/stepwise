import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { createCourse, getProject } from "../api/client";
import type { Project, SkillNode } from "../api/types";

export default function SkillTreePage() {
  const { projectId = "" } = useParams();
  const nav = useNavigate();
  const [project, setProject] = useState<Project | null>(null);
  const [err, setErr] = useState("");
  const [busySkill, setBusySkill] = useState("");

  useEffect(() => {
    getProject(projectId).then(setProject).catch((e) => setErr(e.message));
  }, [projectId]);

  async function start(skill: SkillNode) {
    if (busySkill) return;
    setBusySkill(skill.id);
    setErr("");
    try {
      const course = await createCourse(projectId, skill.id);
      nav(`/courses/${course.id}`);
    } catch (e) {
      setErr(e instanceof Error ? e.message : "打开课程失败");
    } finally {
      setBusySkill("");
    }
  }

  if (err && !project) return <p className="text-sm text-seal">{err}</p>;
  if (!project) return <p className="text-sm text-ink/50">正在读技能树…</p>;

  return (
    <div className="space-y-6">
      <section>
        <p className="text-sm text-ink/50">目标</p>
        <h1 className="text-xl font-serif">{project.jobTitle}</h1>
        <p className="mt-1 text-xs text-ink/40">{project.jobDescription}</p>
      </section>

      {err && <p className="text-sm text-seal">{err}</p>}

      <div className="grid gap-4 md:grid-cols-2">
        {(project.skillTree?.nodes ?? []).map((cat) => (
          <section key={cat.id} className="card space-y-3">
            <h2 className="font-serif text-lg">{cat.name}</h2>
            <ul className="space-y-3">
              {cat.children.map((skill) => (
                <li key={skill.id} data-testid="skill-card" className="rounded-lg border border-line bg-paper/60 p-3">
                  <div className="flex items-start justify-between gap-3">
                    <div>
                      <p className="font-medium">{skill.name}</p>
                      <p className="mt-1 text-xs text-ink/60">{skill.description}</p>
                      {skill.jobRelevance && <p className="mt-1 text-xs text-step">对应 JD：{skill.jobRelevance}</p>}
                    </div>
                    <button
                      data-testid="start-course"
                      className="btn shrink-0 px-3 py-1 text-sm"
                      disabled={Boolean(busySkill)}
                      onClick={() => start(skill)}
                    >
                      {busySkill === skill.id ? "拆单元…" : "开始学习"}
                    </button>
                  </div>
                </li>
              ))}
            </ul>
          </section>
        ))}
      </div>
    </div>
  );
}
