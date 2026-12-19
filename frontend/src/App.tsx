import { useEffect, useState } from "react";
import { Link, Route, Routes, useLocation, useNavigate } from "react-router-dom";
import JobPage from "./pages/JobPage";
import SkillTreePage from "./pages/SkillTreePage";
import CoursePage from "./pages/CoursePage";
import HistoryPage from "./pages/HistoryPage";
import LoginPage from "./pages/LoginPage";
import { ApiError, getMe, logout } from "./api/client";
import { clearAuthSession, getAuthToken, getAuthUser, subscribeAuth, updateAuthUser } from "./api/auth";
import type { AuthUser } from "./api/types";

export default function App() {
  const { pathname } = useLocation();
  const nav = useNavigate();
  const [user, setUser] = useState<AuthUser | null>(() => getAuthUser());

  useEffect(() => subscribeAuth(() => setUser(getAuthUser())), []);

  // 页面加载时校验一次本地 token；只有明确失效才清登录态，网络错误不误伤
  useEffect(() => {
    if (!getAuthToken()) return;
    let alive = true;
    getMe()
      .then((u) => {
        if (alive) updateAuthUser(u);
      })
      .catch((e) => {
        if (!alive) return;
        if (e instanceof ApiError && e.status === 401) clearAuthSession();
      });
    return () => {
      alive = false;
    };
  }, []);

  async function handleLogout() {
    await logout();
    nav("/", { replace: true });
  }

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="topbar-inner">
          <Link to="/" className="brand">
            <span className="brand-icon" aria-hidden="true">
              <svg viewBox="0 0 24 24" width="20" height="20" fill="none">
                <path
                  d="M4 19h4v-4h4v-4h4V7h4"
                  stroke="currentColor"
                  strokeWidth="2.2"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
              </svg>
            </span>
            <span className="brand-text">
              拾级 <em>Stepwise</em>
            </span>
          </Link>

          <div className="topbar-right">
            <nav className="topnav">
              <Link to="/" className={pathname === "/" ? "active" : ""}>
                开始规划
              </Link>
              <Link to="/history" className={pathname === "/history" ? "active" : ""}>
                学习记录
              </Link>
            </nav>

            <div className="auth-area">
              {user ? (
                <>
                  <Link to="/login" className="user-chip" title="查看账号 / 切换账号">
                    <span className="user-avatar" aria-hidden="true">
                      {user.username.slice(0, 1).toUpperCase()}
                    </span>
                    <span className="user-name">{user.username}</span>
                  </Link>
                  <button type="button" className="btn btn-small btn-ghost auth-logout" onClick={handleLogout}>
                    退出
                  </button>
                </>
              ) : (
                <Link
                  to="/login"
                  state={{ from: pathname }}
                  className="btn btn-small btn-primary auth-entry"
                  data-testid="login-entry"
                >
                  登录 / 注册
                </Link>
              )}
            </div>
          </div>
        </div>
      </header>
      <main className="page-main">
        <Routes>
          <Route path="/" element={<JobPage />} />
          <Route path="/projects/:projectId" element={<SkillTreePage />} />
          <Route path="/history" element={<HistoryPage />} />
          <Route path="/login" element={<LoginPage />} />
          <Route path="/courses/:courseId" element={<CoursePage />} />
          <Route path="/courses/:courseId/units/:unitId" element={<CoursePage />} />
          <Route
            path="*"
            element={
              <div className="empty-page">
                <h2>页面不存在</h2>
                <p className="muted">可能是链接过期或输入有误。</p>
                <Link className="btn btn-primary" to="/">
                  回到首页
                </Link>
              </div>
            }
          />
        </Routes>
      </main>
    </div>
  );
}