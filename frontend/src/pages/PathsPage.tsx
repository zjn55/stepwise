import { useState } from "react";
import { Link } from "react-router-dom";
import { deleteProject } from "../api/client";
import { useLibrary } from "../components/Layout";

const HIGHLIGHTS = [
  { icon: "🧭", title: "探索技能", text: "看清每个方向需要学什么" },
  { icon: "🗺️", title: "规划路径", text: "从基础到应用一步步走" },
  { icon: "📈", title: "记录进度", text: "每一级都留下成长足迹" },
  { icon: "💙", title: "保持动力", text: "小步前进也能登上山顶" },
];

function expiryHint(expiresAt: string | null): string {
  if (!expiresAt) return "进行中";
  const ms = new Date(expiresAt).getTime() - Date.now();
  if (Number.isNaN(ms)) return "进行中";
  if (ms <= 0) return "已到回收时间";
  const days = Math.ceil(ms / 86400000);
  if (days <= 1) return "今天到期，回来学一学可续期";
  return `保留 ${days} 天，回来学可续期`;
}

export default function PathsPage() {
  const { projects, loading, error, retry } = useLibrary();
  const [deleting, setDeleting] = useState<string | null>(null);
  const [actionError, setActionError] = useState("");

  const active = projects.filter((p) => !p.completed);
  const completed = projects.filter((p) => p.completed);

  async function archive(projectId: string, title: string) {
    if (deleting) return;
    const ok = window.confirm(
      `确定把「${title}」从我的路径中归档吗？归档后不再显示在路径列表里，也不再占用路径配额。`,
    );
    if (!ok) return;
    setActionError("");
    setDeleting(projectId);
    try {
      await deleteProject(projectId);
      retry();
    } catch (e) {
      setActionError(e instanceof Error ? e.message : "归档失败，请稍后重试");
    } finally {
      setDeleting(null);
    }
  }

  return (
    <section className="history-page paths-page">
      <header className="page-head">
        <div>
          <span className="eyebrow">学习计划</span>
          <h1>我的路径</h1>
          <p className="lead">打开技能树，选择要继续学习的技能。</p>
        </div>
        <Link className="btn btn-primary btn-lg" to="/?new=1">
          新建目标 →
        </Link>
      </header>

      {loading ? (
        <p role="status">加载中…</p>
      ) : error ? (
        <p role="alert">
          {error}
          <button className="btn" onClick={retry}>
            重试
          </button>
        </p>
      ) : !projects.length ? (
        <div className="empty-card">
          <p>还没有学习计划，先创建一个目标吧。</p>
          <Link className="btn btn-primary" to="/?new=1">
            去规划第一步
          </Link>
        </div>
      ) : (
        <>
          {actionError && <div className="alert alert-error">{actionError}</div>}

          {active.length > 0 && (
            <ul className="history-list path-cards">
              {active.map((p, index) => {
                const skills = p.skillTree?.nodes.reduce((sum, c) => sum + c.children.length, 0) ?? 0;
                const percent = Math.max(0, Math.min(100, p.progressPercent ?? 0));
                return (
                  <li key={p.id} className="path-card-wrap">
                    <Link className={`path-card tone-${index % 3}`} to={"/projects/" + p.id}>
                      <div className="path-card-cover">
                        <div className="path-card-cover-glow" />
                        <span className="path-card-kicker">
                          学习路径 · {p.skillTree?.nodes.length ?? 0} 个方向
                        </span>
                        <strong>{p.jobTitle}</strong>
                        <small>{new Date(p.createdAt).toLocaleDateString()} 创建</small>
                      </div>
                      <div className="path-card-body">
                        <div className="path-card-meta">
                          <span className="badge badge-primary">{skills} 项技能</span>
                          <span className="muted small">
                            {percent > 0 ? `已完成 ${percent}%` : "准备开始"}
                          </span>
                        </div>
                        <div className="path-progress">
                          <div className="path-progress-row">
                            <span>学习进度</span>
                            <b>{percent}%</b>
                          </div>
                          <div className="path-progress-bar">
                            <span style={{ width: `${percent}%` }} />
                          </div>
                        </div>
                        <div className="history-main path-card-foot">
                          <span className="path-card-cta">查看技能树 →</span>
                        </div>
                      </div>
                    </Link>
                    <div className="path-card-tools">
                      <span className="muted small">⏳ {expiryHint(p.expiresAt)}</span>
                      <div className="path-card-actions">
                        <Link className="btn btn-primary btn-small" to={`/paths/${p.id}/review`}>
                          复习
                        </Link>
                        <button
                          type="button"
                          className="btn btn-ghost btn-small"
                          disabled={deleting === p.id}
                          onClick={() => void archive(p.id, p.jobTitle)}
                        >
                          {deleting === p.id ? "归档中…" : "归档路径"}
                        </button>
                      </div>
                    </div>
                  </li>
                );
              })}
            </ul>
          )}

          {completed.length > 0 && (
            <section className="completed-paths" aria-label="已完成的学习路径">
              <div className="section-heading-row">
                <div>
                  <h2>已完成的路径</h2>
                  <p className="muted">完整学完的路径会浓缩保存在这里，随时可以点进去回顾。</p>
                </div>
                <span className="achievement-count">
                  已完成 <b>{completed.length}</b> 条
                </span>
              </div>
              <div className="completed-path-grid">
                {completed.map((p) => {
                  const skills =
                    p.skillTree?.nodes.reduce((sum, c) => sum + c.children.length, 0) ?? 0;
                  return (
                    <div key={p.id} className="completed-path-item">
                      <Link className="completed-path-card" to={"/projects/" + p.id}>
                        <span className="completed-path-mark" aria-hidden="true">
                          ✓
                        </span>
                        <div className="completed-path-main">
                          <strong>{p.jobTitle}</strong>
                          <small>
                            {skills} 项技能全部完成 · {new Date(p.createdAt).toLocaleDateString()} 创建
                          </small>
                        </div>
                        <span className="badge badge-success">100%</span>
                        <span className="completed-path-go" aria-hidden="true">
                          →
                        </span>
                      </Link>
                      <Link
                        className="btn btn-primary btn-small completed-path-review"
                        to={`/paths/${p.id}/review`}
                      >
                        复习
                      </Link>
                    </div>
                  );
                })}
              </div>
            </section>
          )}
        </>
      )}

      <div className="feature-strip" aria-label="学习路径特点">
        {HIGHLIGHTS.map((h) => (
          <div className="feature-chip" key={h.title}>
            <span className="feature-chip-icon" aria-hidden="true">
              {h.icon}
            </span>
            <div>
              <strong>{h.title}</strong>
              <small>{h.text}</small>
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}