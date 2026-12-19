import { Link } from "react-router-dom";
import { formatVisitTime, removeLearningRecord } from "../api/history";
import { useLibrary } from "../components/Layout";
export default function HistoryPage() {
  const { history, loading, error, retry } = useLibrary();
  if (loading) return <p role="status">读取记录中…</p>;
  if (error)
    return (
      <p role="alert">
        {error}{" "}
        <button className="btn" onClick={retry}>
          重试
        </button>
      </p>
    );
  return (
    <div className="history-page">
      <Link to="/" className="back-link">
        ← 返回首页
      </Link>

      <header className="page-head">
        <div>
          <span className="eyebrow">学习足迹</span>
          <h1>学习记录</h1>
          <p className="lead">
            这里记录了当前浏览器访问过的课程，点击「继续 / 复习」就能回到那门课程接着学。
          </p>
        </div>
      </header>

      <section className="history-section" data-testid="history-list">
        {history.length === 0 ? (
          <div className="empty-card">
            <p>还没有学习记录。</p>
            <p className="muted">去首页生成一份学习计划，点开一项技能开始学习后，这里就会自动记录。</p>
            <div className="row-gap" style={{ marginTop: 12 }}>
              <Link to="/" className="btn btn-primary">
                去制定学习计划
              </Link>
            </div>
          </div>
        ) : (
          <ul className="history-list">
            {history.map((item) => (
              <li key={item.courseId} className="history-item">
                <div className="history-main">
                  <span className="badge badge-primary">{item.jobTitle || "学习计划"}</span>
                  <h3>{item.skillName}</h3>
                  <p className="muted">最近学习：{formatVisitTime(item.visitedAt)}</p>
                </div>
                <div className="history-actions">
                  <Link className="btn btn-primary" to={`/courses/${item.courseId}`}>
                    继续 / 复习
                  </Link>
                  <button
                    type="button"
                    className="btn btn-ghost btn-small"
                    onClick={() => removeLearningRecord(item.courseId)}
                  >
                    移除记录
                  </button>
                </div>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
