import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { ApiError, createCourse, getProject } from "../api/client";
import type { Project, SkillNode } from "../api/types";
import "./learning.css";

export default function SkillTreePage() {
  const { projectId = "" } = useParams();
  const navigate = useNavigate();
  const [project, setProject] = useState<Project | null>(null);
  const [error, setError] = useState<Error | null>(null);
  const [busySkill, setBusySkill] = useState("");
  const [reload, setReload] = useState(0);

  useEffect(() => {
    let active = true;
    getProject(projectId)
      .then((value) => { if (active) setProject(value); })
      .catch((cause: unknown) => {
        if (active) setError(cause instanceof Error ? cause : new Error("技能树读取失败"));
      });
    return () => { active = false; };
  }, [projectId, reload]);

  async function start(skill: SkillNode) {
    if (busySkill) return;
    setBusySkill(skill.id);
    setError(null);
    try {
      const course = await createCourse(projectId, skill.id);
      navigate(`/courses/${course.id}`);
    } catch (cause) {
      setError(cause instanceof Error ? cause : new Error("打开课程失败"));
    } finally {
      setBusySkill("");
    }
  }

  const categories = (project?.skillTree?.nodes ?? [])
    .filter((node) => node.kind === "category")
    .map((node) => ({ ...node, children: node.children.filter((child) => child.kind === "skill") }))
    .filter((node) => node.children.length > 0);
  const skillCount = categories.reduce((total, category) => total + category.children.length, 0);
  const completedSkills = new Set(project?.completedSkillIds);
  const description = project?.jobDescription ?? "";

  return (
    <div className="learning-page">
      <div className="learning-path">
        <Link to="/" className="page-back">← 返回首页</Link>
      </div>

      {error && (
        <div className="status-message status-message--error mb-5 flex flex-wrap items-center justify-between gap-3" role="alert" data-testid="error-banner">
          <p>{error.message}</p>
          {!project && (error instanceof ApiError && error.status === 404
            ? <Link to="/" className="btn-ghost text-sm">返回首页</Link>
            : <button className="btn-ghost text-sm" type="button" onClick={() => { setError(null); setReload((value) => value + 1); }}>重新加载</button>
          )}
        </div>
      )}
      {!project && !error && (
        <p className="status-message" role="status">正在加载技能树…</p>
      )}

      {project && (
        <div className="skill-spread">
          <div className="learning-cover skill-cover">
            <p className="learning-label">学习目标</p>
            <h1 className="learning-cover-title">{project.jobTitle}</h1>
            {description.length > 160 ? (
              <details className="skill-description">
                <summary>查看目标描述</summary>
                <p>{description}</p>
              </details>
            ) : <p className="skill-description">{description}</p>}
            {skillCount > 0 && (
              <p className="skill-overview">
                {categories.length} 个分类<span aria-hidden="true">/</span>已完成 {completedSkills.size} / {skillCount} 项技能
              </p>
            )}
          </div>
          <section aria-labelledby="skill-groups" className="skill-index">
            <h2 id="skill-groups" className="learning-index-title">选择一项技能开始</h2>
            {skillCount === 0 && (
              <div className="space-y-3">
                <h3 className="font-serif text-xl">尚未起级</h3>
                <p className="text-sm text-ink/65">这个目标还没有可学习的技能。</p>
                <Link to="/" className="btn-ghost">返回首页</Link>
              </div>
            )}
            {categories.map((category) => (
              <section key={category.id} data-testid="tree-category" className="skill-group">
                <header className="skill-group-heading">
                  <h3>{category.name}</h3>
                  {category.description && <p>{category.description}</p>}
                </header>
                <ul>
                  {category.children.map((skill) => {
                    const completed = completedSkills.has(skill.id);
                    return (
                      <li key={skill.id} data-testid="skill-card" className="skill-entry">
                        <div className="skill-identity">
                          <span className="skill-completion-mark" data-completed={completed} aria-hidden="true">
                            {completed && "✓"}
                          </span>
                          <div>
                            <div className="skill-entry-title">
                              <h4>{skill.name}</h4>
                              {completed ? (
                                <span className="skill-completed-label" data-testid="skill-completed">已完成</span>
                              ) : <span className="sr-only">未完成</span>}
                            </div>
                            {skill.description && <p>{skill.description}</p>}
                            {skill.jobRelevance && <p className="skill-relevance">{skill.jobRelevance}</p>}
                          </div>
                        </div>
                        <button
                          type="button"
                          data-testid="start-course"
                          className="learning-link"
                          disabled={Boolean(busySkill)}
                          onClick={() => start(skill)}
                        >
                          {busySkill === skill.id ? "正在准备课程…" : completed ? "复习课程" : "开始学习"}
                          {busySkill !== skill.id && <span aria-hidden="true">↗</span>}
                        </button>
                      </li>
                    );
                  })}
                </ul>
              </section>
            ))}
          </section>
        </div>
      )}
    </div>
  );
}
