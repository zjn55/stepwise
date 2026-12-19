import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { createProject, lastCourseId } from "../api/client";

const SAMPLE_JD =
  "负责 Linux 服务器日常维护、基础故障排查与 Shell 脚本自动化，需要熟悉文件权限与进程管理，能看懂日志。";

export default function JobPage() {
  const nav = useNavigate();
  const [jobTitle, setJobTitle] = useState("");
  const [jd, setJd] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const last = lastCourseId();

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (busy) return;
    setBusy(true);
    setErr("");
    try {
      const project = await createProject(jobTitle.trim(), jd.trim());
      nav(`/projects/${project.id}`);
    } catch (e) {
      setErr(e instanceof Error ? e.message : "生成失败，稍后重试");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-6">
      <section className="space-y-2">
        <h1 className="text-xl font-serif">先说清楚你要去哪儿</h1>
        <p className="text-sm text-ink/60">
          贴一段岗位 JD（或你想学成的样子），我们把路拆成一级级台阶：先学什么、考什么、什么时候能往下走。
        </p>
      </section>

      <form onSubmit={submit} className="card space-y-4">
        <label className="block space-y-1">
          <span className="text-sm">目标名称</span>
          <input
            data-testid="job-title-input"
            className="field"
            placeholder="例如：Linux 运维实习生 / 前端工程师 / 考研英语"
            value={jobTitle}
            onChange={(e) => setJobTitle(e.target.value)}
            required
            maxLength={80}
          />
        </label>

        <label className="block space-y-1">
          <span className="text-sm">岗位描述或学习目标</span>
          <textarea
            data-testid="job-jd-input"
            className="field h-36 resize-y"
            placeholder="把 JD 原文贴进来，越具体拆得越准"
            value={jd}
            onChange={(e) => setJd(e.target.value)}
            required
            minLength={10}
          />
        </label>

        <div className="flex items-center gap-3">
          <button data-testid="submit-job" className="btn" disabled={busy}>
            {busy ? "正在拆台阶…" : "拆成台阶"}
          </button>
          <button type="button" className="btn-ghost" onClick={() => setJd(SAMPLE_JD)}>
            填一段示例
          </button>
          {last && (
            <button
              type="button"
              data-testid="continue-last"
              className="btn-ghost ml-auto"
              onClick={() => nav(`/courses/${last}`)}
            >
              继续上次学习
            </button>
          )}
        </div>

        {err && <p className="text-sm text-seal">{err}</p>}
      </form>

      <p className="text-xs text-ink/40">
        不需要注册。第一次进入会在这台设备上生成一个匿名身份，进度只属于这个浏览器。
      </p>
    </div>
  );
}
