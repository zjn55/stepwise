import { Link, Route, Routes } from "react-router-dom";
import JobPage from "./pages/JobPage";
import SkillTreePage from "./pages/SkillTreePage";
import CoursePage from "./pages/CoursePage";
import UnitPage from "./pages/UnitPage";

export default function App() {
  return (
    <div className="mx-auto min-h-screen max-w-5xl px-5 py-8">
      <header className="mb-8 flex items-end justify-between border-b border-line pb-4">
        <Link to="/" className="text-2xl font-serif tracking-widest">
          拾级 <span className="text-sm text-step">Stepwise</span>
        </Link>
        <span className="text-xs text-ink/50">拾级聚足，连步以上</span>
      </header>

      <Routes>
        <Route path="/" element={<JobPage />} />
        <Route path="/projects/:projectId" element={<SkillTreePage />} />
        <Route path="/courses/:courseId" element={<CoursePage />} />
        <Route path="/courses/:courseId/units/:unitId" element={<UnitPage />} />
        <Route path="*" element={<p className="text-ink/60">页面不存在，回首页重新开始。</p>} />
      </Routes>
    </div>
  );
}
