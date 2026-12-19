import { useEffect, useState } from "react";
import { Link, Navigate, Route, Routes, useLocation } from "react-router-dom";
import JobPage from "./pages/JobPage";
import SkillTreePage from "./pages/SkillTreePage";
import CoursePage from "./pages/CoursePage";
import Layout from "./components/Layout";
import PathsPage from "./pages/PathsPage";
import HistoryPage from "./pages/HistoryPage";
import LoginPage from "./pages/LoginPage";
import ProfilePage from "./pages/ProfilePage";
import ReviewPage from "./pages/ReviewPage";
import { ApiError, getMe } from "./api/client";
import { clearAuthSession, getAuthToken, getAuthUser, subscribeAuth, updateAuthUser } from "./api/auth";
import type { AuthUser } from "./api/types";

export default function App() {
  const location = useLocation();
  const { pathname } = location;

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

  useEffect(() => {
    window.scrollTo(0, 0);
  }, [pathname]);
  return (
    <Layout user={user}>
      <Routes key={pathname === "/login" ? "login" : (user?.id ?? "guest")}>
        <Route path="/" element={<JobPage key={location.key} />} />
        <Route path="/projects/:projectId" element={<SkillTreePage />} />
        <Route path="/paths" element={<PathsPage />} />
        <Route path="/history" element={<HistoryPage />} />
        <Route path="/paths/:projectId/review" element={<ReviewPage />} />
        <Route path="/review" element={<Navigate to="/paths" replace />} />
        <Route path="/login" element={<LoginPage />} />
        <Route path="/profile" element={<ProfilePage />} />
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
    </Layout>
  );
}
