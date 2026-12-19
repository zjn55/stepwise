import { Link } from "react-router-dom";
import { getCompletedSkillIds } from "../api/history";
import { useLibrary } from "../components/Layout";

const HIGHLIGHTS = [
  { icon: "🧭", title: "探索技能", text: "看清每个方向需要学什么" },
  { icon: "🗺️", title: "规划路径", text: "从基础到应用一步步走" },
  { icon: "📈", title: "记录进度", text: "每一级都留下成长足迹" },
  { icon: "💙", title: "保持动力", text: "小步前进也能登上山顶" },
];

export default function PathsPage() {
  const { projects, loading, error, retry } = useLibrary();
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
        <ul className="history-list path-cards">
          {projects.map((p, index) => {
            const skills = p.skillTree?.nodes.reduce((sum, c) => sum + c.children.length, 0) ?? 0;
            const done = getCompletedSkillIds(p.id).length;
            const percent = skills > 0 ? Math.min(100, Math.round((done / skills) * 100)) : 0;
            return (
              <li key={p.id}>
                <Link className={`path-card tone-${index % 3}`} to={"/projects/" + p.id}>
                  <div className="path-card-cover">
                    <div className="path-card-cover-glow" />
                    <span className="path-card-kicker">学习路径 · {p.skillTree?.nodes.length ?? 0} 个方向</span>
                    <strong>{p.jobTitle}</strong>
                    <small>{new Date(p.createdAt).toLocaleDateString()} 创建</small>
                  </div>
                  <div className="path-card-body">
                    <div className="path-card-meta">
                      <span className="badge badge-primary">{skills} 项技能</span>
                      <span className="muted small">{done > 0 ? `已完成 ${done} 项` : "准备开始"}</span>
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
              </li>
            );
          })}
        </ul>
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