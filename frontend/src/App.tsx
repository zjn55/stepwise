import { useEffect, useRef } from "react";
import { Link, Route, Routes, useLocation } from "react-router-dom";
import { lastCourseId } from "./api/client";
import JobPage from "./pages/JobPage";
import SkillTreePage from "./pages/SkillTreePage";
import CoursePage from "./pages/CoursePage";
import UnitPage from "./pages/UnitPage";

export default function App() {
  const { pathname, hash } = useLocation();
  const main = useRef<HTMLElement>(null);
  const last = lastCourseId();
  const isHome = pathname === "/";

  useEffect(() => {
    if (hash === "#shared-plans") {
      const section = document.getElementById("shared-plans");
      if (section) {
        section.querySelector("h2")?.focus({ preventScroll: true });
        section.scrollIntoView({ block: "start" });
        return;
      }
    }
    window.scrollTo({ top: 0, behavior: "instant" });
    if (pathname !== "/") main.current?.focus({ preventScroll: true });
  }, [pathname, hash]);

  return (
    <div className="site">
      <a href="#main-content" className="skip-link">跳至主要内容</a>
      <header className="site-header">
        <div className="site-width site-header-inner">
          <Link to="/" className="site-brand" aria-label="拾级 Stepwise 首页">
            <span className="brand-mark" aria-hidden="true" />
            <span className="brand-name">拾级<span>Stepwise</span></span>
          </Link>
          <nav aria-label="主导航" className="site-nav">
            <Link to="/" aria-current={isHome && !hash ? "page" : undefined}>创建计划</Link>
            <Link to="/#shared-plans" aria-current={isHome && hash === "#shared-plans" ? "location" : undefined}>计划分享</Link>
            {last && (
              <Link className="nav-resume" to={`/courses/${last}`}>我的学习</Link>
            )}
          </nav>
        </div>
      </header>

      <main id="main-content" ref={main} tabIndex={-1} className="site-width site-main">
        <div className="route-enter" key={pathname}>
          <Routes>
            <Route path="/" element={<JobPage />} />
            <Route path="/projects/:projectId" element={<SkillTreePage />} />
            <Route path="/courses/:courseId" element={<CoursePage />} />
            <Route path="/courses/:courseId/units/:unitId" element={<UnitPage />} />
            <Route path="*" element={
              <section className="page-heading">
                <h1 className="page-title">找不到这个页面</h1>
                <Link className="btn-ghost" to="/">回首页</Link>
              </section>
            } />
          </Routes>
        </div>
      </main>
    </div>
  );
}
