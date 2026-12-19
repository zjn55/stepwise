import { FormEvent, useState, useEffect, useRef } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { ApiError, createProject, getCourse } from "../api/client";
import { Icon } from "../components/Cloud";
import { useLibrary } from "../components/Layout";
import Mountain from "../components/Mountain";
import type { Course } from "../api/types";

const suggestions = [
  "前端工程师",
  "后端工程师",
  "游戏策划",
  "Godot 游戏开发",
  "React 作品集",
  "Python 入门",
  "C++ 系统开发",
  "算法工程师",
  "数据分析师",
  "产品经理",
  "UI 设计师",
  "嵌入式开发",
  "人工智能入门",
  "机器学习",
  "数据库开发",
  "考研英语",
];
const SAMPLE = {
  title: "React 作品集",
  goal: "想学会 React 的组件、状态、路由和数据获取，最后做出一个能对外展示的个人作品集网站。",
  base: "我会 HTML 和 CSS，没写过 React，每周能抽出 5 小时左右学习。",
};

export default function JobPage() {
  const nav = useNavigate();

  const [jobTitle, setJobTitle] = useState("");

  const [goalDesc, setGoalDesc] = useState("");
  const [baseDesc, setBaseDesc] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const { user, history, projects, loading, error, retry } = useLibrary();
  const [course, setCourse] = useState<Course | null>(null);
  const [courseError, setCourseError] = useState(false);
  const last = history[0]?.courseId;
  const modal = useRef<HTMLDialogElement>(null);
  const location = useLocation();
  function plan(title: string) {
    if (title !== jobTitle) {
      setGoalDesc("");
      setBaseDesc("");
    }
    setErr("");
    setJobTitle(title);
    modal.current?.showModal();
  }
  useEffect(() => {
    if (location.search === "?new=1") modal.current?.showModal();
  }, [location.search]);
  useEffect(() => {
    if (!last) return;
    let active = true;
    getCourse(last)
      .then((c) => {
        if (active) setCourse(c);
      })
      .catch(() => {
        if (active) setCourseError(true);
      });
    return () => {
      active = false;
    };
  }, [last]);
  async function submit(e?: FormEvent) {
    e?.preventDefault();
    if (busy) return;
    const title = jobTitle.trim();
    const goal = goalDesc.trim();
    const base = baseDesc.trim();
    if (!title) {
      setErr("请先确认目标名称。");
      return;
    }
    if (!goal) {
      setErr("请填写「学习目标描述」：你想学会什么、最终想做出什么。");
      return;
    }
    // 后端仍然只接收 jobTitle + jobDescription，这里把“学习目标描述”和“当前基础”合并成一段描述
    const description = [`学习目标：${goal}`, base ? `当前基础：${base}` : ""].filter(Boolean).join("\n");
    if (description.length < 10) {
      setErr("学习目标描述再写详细一点（合计至少 10 个字），或者补充一下你的当前基础。");
      return;
    }
    if (description.length > 4000) {
      setErr("学习目标和基础描述合计最多 4000 字，精简一下再试。");
      return;
    }
    setBusy(true);
    setErr("");
    try {
      const project = await createProject(title, description);
      nav(`/projects/${project.id}`);
    } catch (e2) {
      if (e2 instanceof ApiError) {
        setErr(e2.code === "AI_FORMAT_INVALID" ? `AI 生成的内容格式未通过校验：${e2.message}` : e2.message);
      } else {
        setErr(e2 instanceof Error ? e2.message : "生成失败，请稍后重试");
      }
    } finally {
      setBusy(false);
    }
  }

  function fillSample() {
    setJobTitle(SAMPLE.title);
    setGoalDesc(SAMPLE.goal);
    setBaseDesc(SAMPLE.base);
    setErr("");
    modal.current?.showModal();
  }

  const combinedLength = goalDesc.trim().length + baseDesc.trim().length;

  return (
    <>
      <Mountain course={course?.id === last ? course : null}>
        <div className="intro">
          <div className="hello flow">
            <Icon name="sun" />
            {user ? "你好，" + user.username : "你好，欢迎来到云阶"}
          </div>
          <h1>
            想学什么？
            <br />从
            <span>
              第一步
              <svg viewBox="0 0 205 17" preserveAspectRatio="none">
                <path fill="#ffc438" d="M1 12Q84 -5 203 6L186 8L199 10Q93 6 6 17Z" />
              </svg>
            </span>
            开始。
          </h1>
          <p>写下你的目标，云阶帮你规划每一步。</p>
          <form
            className="question"
            onSubmit={(e) => {
              e.preventDefault();
              plan(jobTitle);
            }}
          >
            <Icon name="spark" />
            <input
              aria-label="学习目标"
              data-testid="job-title-input"
              maxLength={80}
              placeholder="我想学会做一个网站…"
              value={jobTitle}
              onChange={(e) => {
                setJobTitle(e.target.value);
                setBaseDesc("");
                setGoalDesc("");
              }}
            />
            <button className="primary" data-testid="confirm-job-title">
              规划路径 <Icon name="arrow" />
            </button>
          </form>
          <div className="flow ideas">
            <span>试试看</span>
            {["前端工程师", "Python 入门", "考研英语"].map((v) => (
              <button key={v} onClick={() => plan(v)}>
                {v}
              </button>
            ))}
            <button onClick={fillSample}>填入示例</button>
          </div>
        </div>
      </Mountain>
      {(!last || course?.id !== last) && (
        <section className="content">
          {loading ? (
            <p role="status">正在读取学习路径…</p>
          ) : error ? (
            <p role="alert">
              {error}
              <button className="btn" onClick={retry}>
                重试
              </button>
            </p>
          ) : courseError ? (
            <p>
              课程暂时无法读取，<Link to="/paths">查看我的路径 →</Link>
            </p>
          ) : last ? (
            <p role="status">正在读取课程…</p>
          ) : projects.length ? (
            <>
              <div className="row heading">
                <h2>我的路径</h2>
                <Link to="/paths">查看全部 →</Link>
              </div>
              {projects.slice(0, 3).map((p) => (
                <Link key={p.id} className="path-link row" to={"/projects/" + p.id}>
                  {p.jobTitle}
                  <Icon name="go" />
                </Link>
              ))}
            </>
          ) : (
            <>
              <div className="row heading">
                <h2>选择一个起点</h2>
                <button onClick={() => plan("")}>自定义目标 →</button>
              </div>
              <div className="suggestions">
                {suggestions.map((v) => (
                  <button key={v} onClick={() => plan(v)}>
                    {v}
                  </button>
                ))}
              </div>
            </>
          )}
        </section>
      )}
      <dialog
        className="planner"
        ref={modal}
        aria-label="新建目标"
        onCancel={(e) => {
          if (busy) e.preventDefault();
        }}
      >
        <div className="row">
          <h2>规划学习路径</h2>
          <button className="close" aria-label="关闭" disabled={busy} onClick={() => modal.current?.close()}>
            ×
          </button>
        </div>
        <form className="plan-form" onSubmit={submit}>
          <label className="form-field">
            <span className="field-label">目标名称</span>
            <input
              className="input"
              maxLength={80}
              autoFocus
              required
              value={jobTitle}
              onChange={(e) => {
                setJobTitle(e.target.value);
                setBaseDesc("");
                setGoalDesc("");
              }}
              disabled={busy}
              placeholder="例如：前端工程师"
            />
          </label>
          <button type="button" className="back-link" disabled={busy} onClick={fillSample}>
            填入示例
          </button>
          <div className="plan-fields">
            <label className="form-field">
              <span className="field-label">学习目标描述</span>
              <span className="field-hint">
                你想学会什么、想做到什么程度或做出什么成果？也可以直接粘贴岗位 JD 原文
              </span>
              <textarea
                className="input textarea"
                data-testid="job-jd-input"
                placeholder="例如：想学会 React 的组件、状态、路由和数据获取，最后做出一个能对外展示的个人作品集网站。"
                value={goalDesc}
                rows={5}
                disabled={busy}
                onChange={(e) => setGoalDesc(e.target.value)}
              />
            </label>

            <label className="form-field">
              <span className="field-label">个人当前基础</span>
              <span className="field-hint">
                现在的起点是什么：会什么、没接触过什么、每周大概能投入多少时间
              </span>
              <textarea
                className="input textarea"
                data-testid="job-base-input"
                placeholder="例如：我会 HTML 和 CSS，没写过 React，每周能抽出 5 小时左右学习。"
                value={baseDesc}
                rows={3}
                disabled={busy}
                onChange={(e) => setBaseDesc(e.target.value)}
              />
            </label>
          </div>

          <div className="desc-total">已填写 {combinedLength} 字，请简要说明学习目标与现有基础。</div>

          {err && (
            <div className="alert alert-error" role="alert">
              <span>{err}</span>
              {err.includes("AI 生成") && (
                <button
                  type="button"
                  className="btn btn-small btn-ghost"
                  onClick={() => submit()}
                  disabled={busy}
                >
                  重新生成
                </button>
              )}
            </div>
          )}

          <div className="plan-actions">
            <button type="submit" className="btn btn-primary btn-lg" data-testid="submit-job" disabled={busy}>
              {busy ? "AI 正在拆解目标…" : "生成我的学习台阶 →"}
            </button>
            {busy && (
              <span className="muted">正在调用 AI 生成技能树，通常需要 3—10 秒，请不要关闭页面。</span>
            )}
          </div>
        </form>
      </dialog>
    </>
  );
}
