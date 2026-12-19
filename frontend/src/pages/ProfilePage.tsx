import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { getLearningStats, logout } from "../api/client";
import type { LearningStats } from "../api/types";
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

function formatDate(value: string | null | undefined): string {
  if (!value) return "—";
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return value;
  return `${d.getFullYear()}/${String(d.getMonth() + 1).padStart(2, "0")}/${String(d.getDate()).padStart(2, "0")}`;
}

export default function ProfilePage() {
  const { user, projects, history } = useLibrary();
  const nav = useNavigate();
  const [stats, setStats] = useState<LearningStats>(EMPTY_STATS);
  const [signingOut, setSigningOut] = useState(false);

  useEffect(() => {
    let alive = true;
    getLearningStats()
      .then((res) => {
        if (alive) setStats(res);
      })
      .catch(() => {});
    return () => {
      alive = false;
    };
  }, [user?.id]);

  const displayName = user?.username || "访客用户";
  const initial = user ? user.username[0].toUpperCase() : "访";
  const isGuest = !user;

  async function handleSignOut() {
    setSigningOut(true);
    await logout().catch(() => {});
    setSigningOut(false);
    nav("/");
  }

  return (
    <div className="profile-page">
      <Link to="/" className="back-link">
        ← 返回首页
      </Link>

      <header className="page-head">
        <div>
          <span className="eyebrow">个人中心</span>
          <h1>我的个人信息</h1>
          <p className="lead">查看账号信息与学习概况，管理你的云阶身份。</p>
        </div>
        <div className="page-head-art" aria-hidden="true">
          <span>Hi, learner</span>
          <strong>继续向上吧！</strong>
        </div>
      </header>

      <section className="profile-hero">
        <div className="profile-avatar" aria-hidden="true">
          {initial}
        </div>
        <div className="profile-hero-main">
          <div className="profile-name-row">
            <h2>{displayName}</h2>
            <span className={"badge " + (isGuest ? "badge-warm" : "badge-success")}>
              {isGuest ? "访客身份" : "登录账号"}
            </span>
          </div>
          <p className="muted">
            {isGuest
              ? "当前数据保存在本浏览器中，登录后可跨设备找回学习计划。"
              : "你的学习计划与进度已关联到当前账号，可跨设备继续学习。"}
          </p>
          <div className="profile-hero-actions">
            {isGuest ? (
              <Link className="btn btn-primary" to="/login">
                登录 / 注册
              </Link>
            ) : (
              <button type="button" className="btn btn-ghost" disabled={signingOut} onClick={handleSignOut}>
                {signingOut ? "退出中…" : "退出登录"}
              </button>
            )}
            <Link className="btn btn-ghost" to="/paths">
              我的路径
            </Link>
            <Link className="btn btn-ghost" to="/history">
              学习记录
            </Link>
          </div>
        </div>
        <div className="profile-hero-stats">
          <div>
            <b>{stats.currentStreakDays}</b>
            <span>连续学习（天）</span>
          </div>
          <div>
            <b>{stats.activeDays}</b>
            <span>累计学习（天）</span>
          </div>
          <div>
            <b>{projects.length}</b>
            <span>学习计划</span>
          </div>
        </div>
      </section>

      <div className="profile-grid">
        <section className="profile-card">
          <div className="section-heading-row">
            <div>
              <h2>账号信息</h2>
              <p className="muted">当前登录身份的详细资料。</p>
            </div>
          </div>
          <dl className="profile-info-list">
            <div>
              <dt>用户名</dt>
              <dd>{displayName}</dd>
            </div>
            <div>
              <dt>账号类型</dt>
              <dd>{isGuest ? "访客（当前浏览器）" : "已登录账号"}</dd>
            </div>
            <div>
              <dt>注册时间</dt>
              <dd>{isGuest ? "—" : formatDate(user?.createdAt)}</dd>
            </div>
            <div>
              <dt>最近学习</dt>
              <dd>{formatDate(stats.lastStudiedAt)}</dd>
            </div>
          </dl>
        </section>

        <section className="profile-card">
          <div className="section-heading-row">
            <div>
              <h2>学习概况</h2>
              <p className="muted">你在云阶留下的学习足迹。</p>
            </div>
          </div>
          <div className="profile-mini-stats">
            <div>
              <span className="stat-icon" aria-hidden="true">
                🧗
              </span>
              <b>{stats.unitsCompleted}</b>
              <small>已完成单元</small>
            </div>
            <div>
              <span className="stat-icon" aria-hidden="true">
                🎯
              </span>
              <b>{stats.averageQuizScore == null ? "--" : Math.round(stats.averageQuizScore)}</b>
              <small>小测平均分</small>
            </div>
            <div>
              <span className="stat-icon" aria-hidden="true">
                📚
              </span>
              <b>{stats.courses}</b>
              <small>已生成课程</small>
            </div>
            <div>
              <span className="stat-icon" aria-hidden="true">
                🕘
              </span>
              <b>{history.length}</b>
              <small>最近学习记录</small>
            </div>
          </div>
          <div className="profile-tip">
            <span aria-hidden="true">💡</span>
            <p>想继续学习时，可以从「我的路径」打开技能树，或到「学习记录」接着上次的课程继续。</p>
          </div>
        </section>
      </div>
    </div>
  );
}