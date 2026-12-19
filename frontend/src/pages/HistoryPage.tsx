import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { getAchievements, getLearningStats } from "../api/client";
import { formatVisitTime, removeLearningRecord } from "../api/history";
import type { Achievements, LearningStats } from "../api/types";
import { useLibrary } from "../components/Layout";

export default function HistoryPage() {
  const { history, loading, error, retry } = useLibrary();
  const [stats, setStats] = useState<LearningStats | null>(null);
  const [achievements, setAchievements] = useState<Achievements | null>(null);

  const [group, setGroup] = useState(0);
  const [failed, setFailed] = useState(false);
  const [reload, setReload] = useState(0);
  useEffect(() => {
    setFailed(false);
    let alive = true;
    getLearningStats()
      .then((res) => {
        if (alive) setStats(res);
      })
      .catch(() => {
        if (alive) setFailed(true);
      });
    getAchievements()
      .then((res) => {
        if (alive) setAchievements(res);
      })
      .catch(() => {
        if (alive) setFailed(true);
      });
    return () => {
      alive = false;
    };
  }, [reload]);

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

  const groups = ["单元成就", "技能成就", "学习足迹"];
  const items = (achievements?.items ?? [])
    .filter(({ id }) => {
      if (id === "first_unit" || id.startsWith("units_")) return group === 0;
      if (id === "first_skill" || id.startsWith("skills_")) return group === 1;
      return group === 2;
    })
    .sort((a, b) => a.target - b.target);
  const next = items.find((item) => !item.unlocked);
  const statCards = stats
    ? [
        {
          icon: "🔥",
          label: "连续学习",
          value: stats.currentStreakDays,
          unit: "天",
          tone: "warm",
          hint: `最长 ${stats.longestStreakDays} 天`,
        },
        {
          icon: "📅",
          label: "累计学习",
          value: stats.activeDays,
          unit: "天",
          tone: "blue",
          hint: "有学习记录的天数",
        },
        {
          icon: "🧗",
          label: "完成单元",
          value: stats.unitsCompleted,
          unit: "个",
          tone: "sky",
          hint: `共 ${stats.unitsTotal} 个单元`,
        },
        {
          icon: "🎯",
          label: "小测平均",
          value: stats.averageQuizScore == null ? "--" : Math.round(stats.averageQuizScore),
          unit: "分",
          tone: "gold",
          hint: `${stats.quizAttempts} 次作答`,
        },
      ]
    : [];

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
            记录每一次学习，见证每一步成长。这里保留了当前浏览器访问过的课程，点击「继续 /
            复习」就能回到那门课接着学。
          </p>
        </div>
        <div className="page-head-art" aria-hidden="true">
          <span>每一步</span>
          <strong>都算数！</strong>
        </div>
      </header>

      {stats && (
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
      )}

      {failed && (
        <p role="alert">
          部分学习数据暂时无法读取。
          <button className="btn" onClick={() => setReload((x) => x + 1)}>
            重试
          </button>
        </p>
      )}
      {achievements && (
        <section className="achievements-section" aria-label="我的成就">
          <div className="section-heading-row">
            <div>
              <h2>我的成就</h2>
              <p className="muted">
                {stats && (
                  <>
                    累计完成 {stats.unitsCompleted} 个单元，掌握 {stats.skillsCompleted} 项技能。
                  </>
                )}
                重复学习同一单元只计一次。
              </p>
            </div>
            <span className="achievement-count">
              已解锁 <b>{achievements.unlockedCount}</b> / {achievements.totalCount}
            </span>
          </div>
          <div className="badge-tools">
            <div className="badge-tabs" role="group" aria-label="成就分类">
              {groups.map((label, i) => (
                <button key={label} aria-pressed={i === group} onClick={() => setGroup(i)}>
                  {label}
                </button>
              ))}
            </div>
            <span role="status">
              {next ? (
                <>
                  下一枚 · <b>{next.title}</b>
                  {group < 2 && (
                    <>
                      　还差 {next.target - next.progress} {group === 0 ? "个单元" : "项技能"}
                    </>
                  )}
                </>
              ) : (
                "本组已全部解锁"
              )}
            </span>
          </div>
          <div className="achievement-grid">
            {items.map((a) => (
              <article
                className={"achievement-card" + (a.unlocked ? " unlocked" : "")}
                key={a.id}
                data-testid={"badge-" + a.id}
              >
                <span className="achievement-medal" aria-hidden="true">
                  {a.icon}
                </span>
                <div className="achievement-info">
                  <h3>{a.title}</h3>
                  <p>{a.description}</p>
                  {a.unlocked && a.unlockedAt && (
                    <time dateTime={a.unlockedAt}>
                      {new Date(a.unlockedAt).toLocaleDateString("zh-CN")} 解锁
                    </time>
                  )}
                  <div className="achievement-progress">
                    <div className="achievement-bar">
                      <span
                        style={{
                          width: a.unlocked
                            ? "100%"
                            : `${Math.min(100, Math.round((a.progress / Math.max(1, a.target)) * 100))}%`,
                        }}
                      />
                    </div>
                    <small>{a.unlocked ? "已达成" : `${Math.min(a.progress, a.target)} / ${a.target}`}</small>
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
