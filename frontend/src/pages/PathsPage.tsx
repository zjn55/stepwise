import { Link } from "react-router-dom";
import { useLibrary } from "../components/Layout";
export default function PathsPage() {
  const { projects, loading, error, retry } = useLibrary();
  return (
    <section className="history-page">
      <header className="page-head row">
        <div>
          <span className="eyebrow">学习计划</span>
          <h1>我的路径</h1>
          <p className="muted">打开技能树，选择要继续学习的技能。</p>
        </div>
        <Link className="btn btn-primary" to="/?new=1">
          新建目标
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
        <p className="empty-card">还没有学习计划，先创建一个目标吧。</p>
      ) : (
        <ul className="history-list">
          {projects.map((p) => (
            <li key={p.id}>
              <Link className="history-item" to={"/projects/" + p.id}>
                <div className="history-main">
                  <h3>{p.jobTitle}</h3>
                  <small className="muted">
                    {new Date(p.createdAt).toLocaleDateString()} · {p.skillTree?.nodes.length ?? 0} 个方向
                  </small>
                </div>
                <span>查看技能树 →</span>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
