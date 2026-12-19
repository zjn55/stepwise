import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { getAchievements, getLearningStats } from "../api/client";
import { formatVisitTime, removeLearningRecord } from "../api/history";
import type { Achievements, LearningStats } from "../api/types";
import { useLibrary } from "../components/Layout";

const EMPTY_STATS: LearningStats = {
  projects: 0,
  courses: 0,
  skillsTotal: 0,
  skillsCompleted: 0,
  unitsTotal: 0,
  unitsCompleted: 0,
  estimatedMinutes: 0,
  quizAttempts: 0,
  averageQuizScore: null,
  reviewAttempts: 0,
  averageReviewScore: null,
  activeDays: 0,
  currentStreakDays: 0,
  longestStreakDays: 0,
  lastStudiedAt: null,
  recentEvents: [],
};

export default function HistoryPage() {
  const { history, loading, error, retry } = useLibrary();
  const [stats, setStats] = useState<LearningStats>(EMPTY_STATS);
  const [achievements, setAchievements] = useState<Achievements | null>(null);

  useEffect(() => {
    let alive = true;
    getLearningStats()
      .then((res) => {
        if (alive) setStats(res);
      })
      .catch(() => {});
    getAchievements()
      .then((res) => {
        if (alive) setAchievements(res);
      })
      .catch(() => {});
    return () => {
      alive = false;
    };
  }, []);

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

  const statCards = [
    { icon: "🔥", label: "连续学习", value: stats.currentStreakDays, unit: "天", tone: "warm", hint: `最长 ${stats.longestStreakDays} 天` },
    { icon: "📅", label: "累计学习", value: stats.activeDays, unit: "天", tone: "blue", hint: "有学习记录的天数" },
    { icon: "🧗", label: "完成单元", value: stats.unitsCompleted, unit: "个", tone: "sky", hint: `共 ${stats.unitsTotal} 个单元` },
    { icon: "🎯", label: "小测平均", value: stats.averageQuizScore == null ? "--" : Math.round(stats.averageQuizScore), unit: "分", tone: "gold", hint: `${stats.quizAttempts} 次作答` },
  ];

  return (
    <div className="history-page achievements-page">
      <Link to="/" className="back-link">
        ← 返回首页
      </Link>

      <header className="page-head">
        <div>
          <span className="eyebrow">学习足迹</span>
          <h1>学习记录与成就</h1>
          <p className="lead">
            记录每一次学习，见证每一步成长。这里保留了当前浏览器访问过的课程，点击「继续 / 复习」就能回到那门课接着学。
          </p>
        </div>
        <div className="page-head-art" aria-hidden="true">
          <span>每一步</span>
          <strong>都算数！</strong>
        </div>
      </header>

      <section className="stat-grid" aria-label="学习统计">
        {statCards.map((s) => (
          <div className={`stat-card tone-${s.tone}`} key={s.label}>
            <span className="stat-icon" aria-hidden="true">
              {s.icon}
            </span>
            <div>
              <span className="stat-card-label">{s.label}</span>
              <div className="stat-card-value">
                <b>{s.value}</b>
                <small>{s.unit}</small>
              </div>
              <span className="stat-card-hint">{s.hint}</span>
            </div>
          </div>
        ))}
      </section>

      {achievements && (
        <section className="achievements-section" aria-label="我的成就">
          <div className="section-heading-row">
            <div>
              <h2>我的成就</h2>
              <p className="muted">解锁更多成就，记录你的进步与坚持。</p>
            </div>
            <span className="achievement-count">
              已解锁 <b>{achievements.unlockedCount}</b> / {achievements.totalCount}
            </span>
          </div>
          <div className="achievement-grid">
            {achievements.items.map((a) => (
              <article className={"achievement-card" + (a.unlocked ? " unlocked" : "")} key={a.id}>
                <span className="achievement-medal" aria-hidden="true">
                  {a.icon}
                </span>
                <div className="achievement-info">
                  <h3>{a.title}</h3>
                  <p>{a.description}</p>
                  <div className="achievement-progress">
                    <div className="achievement-bar">
                      <span style={{ width: `${Math.min(100, Math.round((a.progress / Math.max(1, a.target)) * 100))}%` }} />
                    </div>
                    <small>
                      {a.unlocked ? "已达成" : `${Math.min(a.progress, a.target)} / ${a.target}`}
                    </small>
                  </div>
                </div>
              </article>
            ))}
          </div>
        </section>
      )}

      <section className="history-section" data-testid="history-list">
        <div className="section-heading-row">
          <div>
            <h2>最近学习</h2>
            <p className="muted">点击课程卡片继续学习或复习。</p>
          </div>
        </div>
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
          <ul className="history-list record-cards">
            {history.map((item) => (
              <li key={item.courseId} className="record-card">
                <div className="record-cover" aria-hidden="true">
                  <span>{item.jobTitle?.slice(0, 1) || "学"}</span>
                </div>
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