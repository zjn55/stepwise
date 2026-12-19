import { FormEvent, useState, useEffect, useRef } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { ApiError, createProject, getCourse, listTemplates, uploadFile } from "../api/client";
import { Icon } from "../components/Cloud";
import { useLibrary } from "../components/Layout";
import Mountain from "../components/Mountain";
import type { Course, PlanTemplate } from "../api/types";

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
const SAMPLE = "我会 HTML 和 CSS，想用 React 做一个个人作品集网站，每周能学 5 小时。";

const RECOMMENDED = [
  { value: "前端工程师", icon: "💻", desc: "HTML / CSS / React 全栈入门" },
  { value: "Python 入门", icon: "🐍", desc: "语法、脚本与数据处理" },
  { value: "考研英语", icon: "📖", desc: "词汇、长难句与阅读训练" },
];

const SUGGESTION_ICONS: Record<string, string> = {
  前端工程师: "💻",
  后端工程师: "🖥️",
  游戏策划: "🎮",
  "Godot 游戏开发": "🕹️",
  "React 作品集": "⚛️",
  "Python 入门": "🐍",
  "C++ 系统开发": "⚙️",
  算法工程师: "🧮",
  数据分析师: "📊",
  产品经理: "📋",
  "UI 设计师": "🎨",
  嵌入式开发: "🔌",
  人工智能入门: "🤖",
  机器学习: "🧠",
  数据库开发: "🗄️",
  考研英语: "📖",
};

export default function JobPage() {
  const nav = useNavigate();
  const input = useRef<HTMLTextAreaElement>(null);
  const picker = useRef<HTMLInputElement>(null);
  const [text, setText] = useState("");
  const [templates, setTemplates] = useState<PlanTemplate[]>([]);
  const [templateId, setTemplateId] = useState("");
  const [files, setFiles] = useState<File[]>([]);
  const uploaded = useRef(new WeakMap<File, string>());
  const length = Array.from(text).length;
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const { user, history, projects, loading, error, retry } = useLibrary();
  const [course, setCourse] = useState<Course | null>(null);
  const [courseError, setCourseError] = useState(false);
  const last = history[0]?.courseId;
  const location = useLocation();
  function plan(value: string) {
    if (busy) return;
    setText(value);
    setTemplateId("");
    setErr("");
    input.current?.focus();
    input.current?.scrollIntoView({ block: "center" });
  }
  useEffect(() => {
    if (location.search === "?new=1") input.current?.focus();
  }, [location.key, location.search]);
  useEffect(() => {
    listTemplates()
      .then(setTemplates)
      .catch(() => setTemplates([]));
  }, [user?.id]);
  function attach(selected: File[]) {
    if (files.length + selected.length > 5) return setErr("最多添加 5 个附件。");
    if (selected.some((f) => !/\.(txt|docx|pdf)$/i.test(f.name)))
      return setErr("仅支持 TXT、DOCX 和 PDF 文件。");
    if (selected.some((f) => f.size > 10 * 1024 * 1024)) return setErr("每个文件不能超过 10 MB。");
    setFiles([...files, ...selected]);
    setErr("");
  }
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
  async function submit(e: FormEvent) {
    e.preventDefault();
    if (busy) return;
    const userInput = text.trim();
    if (!userInput && !templateId) {
      input.current?.focus();
      return setErr("请写下你想学的内容，或选择一个预设计划。");
    }
    if (length > 4000) return setErr("最多输入 4000 字，请精简后再试。");
    setBusy(true);
    setErr("");
    try {
      const fileIds = [];
      for (const file of files) {
        const id = uploaded.current.get(file) ?? (await uploadFile(file)).fileId;
        uploaded.current.set(file, id);
        fileIds.push(id);
      }
      const project = await createProject({
        ...(userInput && { userInput }),
        ...(templateId && { templateId }),
        ...(fileIds.length > 0 && { fileIds }),
      });
      nav(`/projects/${project.id}`);
    } catch (error) {
      if (error instanceof ApiError && error.code === "NOT_FOUND") uploaded.current = new WeakMap();
      setErr(error instanceof Error ? error.message : "生成失败，请稍后重试。");
    } finally {
      setBusy(false);
    }
  }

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
          <form onSubmit={submit}>
            <div className="question">
              <Icon name="spark" />
              <textarea
                ref={input}
                rows={1}
                aria-label="你想学什么"
                data-testid="user-input"
                placeholder={templateId ? "可以补充你的想法，也可以直接生成" : "我想学会做一个网站…"}
                value={text}
                disabled={busy}
                onChange={(e) => {
                  setText(e.target.value);
                  setErr("");
                }}
                onKeyDown={(e) => {
                  if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
                    e.preventDefault();
                    e.currentTarget.form?.requestSubmit();
                  }
                }}
              />
              <button type="submit" className="primary" data-testid="submit-job" disabled={busy}>
                {busy ? "生成中…" : "规划路径"} <Icon name="arrow" />
              </button>
            </div>
            <div className="plan-tools flow">
              <input
                hidden
                multiple
                ref={picker}
                type="file"
                accept=".txt,.docx,.pdf"
                disabled={busy}
                onChange={(e) => {
                  attach(Array.from(e.target.files ?? []));
                  e.target.value = "";
                }}
              />
              <button
                type="button"
                disabled={busy || files.length >= 5}
                onClick={() => picker.current?.click()}
                title="TXT、DOCX 或 PDF，最多 5 个，每个不超过 10 MB"
              >
                ＋ 附件
              </button>
              {templates.length > 0 && (
                <select
                  aria-label="预设计划"
                  disabled={busy}
                  value={templateId}
                  onChange={(e) => {
                    setTemplateId(e.target.value);
                    setErr("");
                  }}
                >
                  <option value="">预设计划</option>
                  {templates.map((t) => (
                    <option key={t.id} value={t.id}>
                      {t.title}
                    </option>
                  ))}
                </select>
              )}
              <button type="button" disabled={busy} onClick={() => plan(SAMPLE)}>
                填入示例
              </button>
              {length > 0 && <small>{length} / 4000</small>}
            </div>
            {files.length > 0 && (
              <div className="plan-files flow">
                {files.map((f, i) => (
                  <button
                    type="button"
                    key={i}
                    disabled={busy}
                    title={f.name}
                    aria-label={"移除 " + f.name}
                    onClick={() => {
                      setFiles(files.filter((_, j) => i !== j));
                      setErr("");
                    }}
                  >
                    {f.name} ×
                  </button>
                ))}
              </div>
            )}
            {err && (
              <div role="alert" className="plan-error">
                {err}
              </div>
            )}
          </form>
          <div className="reco-block">
            <div className="reco-title flow">
              <span>推荐方向</span>
              <button type="button" disabled={busy} onClick={() => plan("")}>
                换一批 ↻
              </button>
            </div>
            <div className="reco-row">
              {RECOMMENDED.map((item) => (
                <button
                  type="button"
                  className="reco-card"
                  disabled={busy}
                  key={item.value}
                  onClick={() => plan(item.value)}
                >
                  <span className="reco-card-icon" aria-hidden="true">
                    {item.icon}
                  </span>
                  <span>
                    <strong>{item.value}</strong>
                    <small>{item.desc}</small>
                  </span>
                  <Icon name="go" />
                </button>
              ))}
            </div>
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
                    <span className="suggestion-icon" aria-hidden="true">
                      {SUGGESTION_ICONS[v] ?? "✦"}
                    </span>
                    <span>{v}</span>
                  </button>
                ))}
              </div>
            </>
          )}
        </section>
      )}
    </>
  );
}
