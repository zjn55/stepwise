import { CSSProperties, FormEvent, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { ApiError, createProject, lastCourseId } from "../api/client";
import { formatVisitTime, getLearningHistory } from "../api/history";

const SAMPLE = {
  title: "React 作品集",
  goal: "想学会 React 的组件、状态、路由和数据获取，最后做出一个能对外展示的个人作品集网站。",
  base: "我会 HTML 和 CSS，没写过 React，每周能抽出 5 小时左右学习。",
};

/** 气泡里的候选目标：位置、大小、倾斜和漂浮轨迹都错开，看起来像散落在画布上的气泡。 */
const BUBBLES = [
  { name: "前端工程师", x: 7, y: 22, size: "lg", tone: "", tilt: -5, dx: 24, dy: -17, dur: 9.5, delay: -1.2, rot: 3 },
  { name: "后端工程师", x: 20, y: 53, size: "md", tone: "", tilt: 4, dx: -21, dy: 16, dur: 11, delay: -4.5, rot: -2.5 },
  { name: "游戏策划", x: 32, y: 18, size: "lg", tone: "warm", tilt: -3, dx: 18, dy: 20, dur: 11.5, delay: -7.8, rot: 2.5 },
  { name: "Godot 游戏开发", x: 44, y: 54, size: "md", tone: "", tilt: 6, dx: -24, dy: -14, dur: 12.5, delay: -2.6, rot: -3.5 },
  { name: "React 作品集", x: 56, y: 20, size: "lg", tone: "sage", tilt: -4, dx: 22, dy: 17, dur: 10, delay: -6.1, rot: 3 },
  { name: "Python 入门", x: 67, y: 47, size: "md", tone: "", tilt: 3, dx: -18, dy: 15, dur: 13, delay: -9.4, rot: -3 },
  { name: "C++ 系统开发", x: 79, y: 22, size: "md", tone: "", tilt: 5, dx: 21, dy: -20, dur: 11.5, delay: -3.2, rot: 2.5 },
  { name: "算法工程师", x: 91, y: 54, size: "lg", tone: "warm", tilt: -4, dx: -22, dy: 15, dur: 11, delay: -8.1, rot: -2.5 },
  { name: "数据分析师", x: 9, y: 82, size: "md", tone: "", tilt: 3, dx: 21, dy: -16, dur: 12, delay: -5.2, rot: -2.5 },
  { name: "产品经理", x: 24, y: 74, size: "sm", tone: "", tilt: -6, dx: -16, dy: 19, dur: 10.5, delay: -7.4, rot: 3.5 },
  { name: "UI 设计师", x: 36, y: 87, size: "sm", tone: "sage", tilt: 6, dx: 20, dy: 10, dur: 12, delay: -1.8, rot: -3 },
  { name: "嵌入式开发", x: 48, y: 88, size: "md", tone: "", tilt: -3, dx: 15, dy: -12, dur: 11.5, delay: -6.7, rot: 2 },
  { name: "人工智能入门", x: 61, y: 85, size: "md", tone: "warm", tilt: 4, dx: 12, dy: -16, dur: 12.5, delay: -4.1, rot: -2.5 },
  { name: "机器学习", x: 74, y: 65, size: "sm", tone: "", tilt: -5, dx: -10, dy: 12, dur: 13, delay: -9.1, rot: 3 },
  { name: "数据库开发", x: 82, y: 86, size: "md", tone: "", tilt: 5, dx: 22, dy: 10, dur: 11, delay: -3.6, rot: -3 },
  { name: "考研英语", x: 95, y: 83, size: "sm", tone: "sage", tilt: -4, dx: -15, dy: -15, dur: 12, delay: -8.6, rot: 2.5 },
];

export default function JobPage() {
  const nav = useNavigate();
  const [step, setStep] = useState<0 | 1>(0);
  const [jobTitle, setJobTitle] = useState("");
  const [titleFocused, setTitleFocused] = useState(false);
  const [goalDesc, setGoalDesc] = useState("");
  const [baseDesc, setBaseDesc] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [history] = useState(() => getLearningHistory());
  const last = lastCourseId();

  function confirmTitle(e?: FormEvent) {
    e?.preventDefault();
    const title = jobTitle.trim();
    if (!title) {
      setErr("先点一个小气泡选目标，或者点下面的大气泡输入目标名称。");
      return;
    }
    setErr("");
    setStep(1);
  }

  async function submit(e?: FormEvent) {
    e?.preventDefault();
    if (busy) return;
    const title = jobTitle.trim();
    const goal = goalDesc.trim();
    const base = baseDesc.trim();
    if (!title) {
      setStep(0);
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
        setErr(
          e2.code === "AI_FORMAT_INVALID"
            ? `AI 生成的内容格式未通过校验：${e2.message}`
            : e2.message,
        );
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
    setStep(1);
  }

  const combinedLength = goalDesc.trim().length + baseDesc.trim().length;

  return (
    <div className="home-page">
      <section className="hero">
        <div className="hero-copy">
          <span className="eyebrow">AI 个性化学习路径</span>
          <h1>
            把你想学的，
            <br />
            拆成一步步<span className="accent">走得上去</span>的台阶。
          </h1>
          <p className="hero-lead">
            输入一个目标（岗位 JD 或你想学成的样子），拾级会先把它拆成一张<strong>技能树</strong>，
            标清先学什么、后学什么；点开任意一项技能，再生成按单元排好的<strong>讲解、示例和小测</strong>。
            每一级学完通过测验，才解锁下一级。
          </p>
        </div>

        <div className="hero-stairs" aria-label="学习步骤">
          <ol className="hero-steps">
            <li className="hero-step hero-step-1">
              <div className="hero-step-card">
                <span className="step-num">1</span>
                <div>
                  <strong>说出目标</strong>
                  <p>点一个气泡或手动输入目标名称</p>
                </div>
              </div>
              <div className="stair-block" aria-hidden="true">
                <span className="stair-top" />
                <span className="stair-front" />
                <span className="stair-side" />
              </div>
            </li>
            <li className="hero-step hero-step-2">
              <div className="hero-step-card">
                <span className="step-num">2</span>
                <div>
                  <strong>生成技能树</strong>
                  <p>AI 拆出分类和技能，箭头标出学习先后顺序</p>
                </div>
              </div>
              <div className="stair-block" aria-hidden="true">
                <span className="stair-top" />
                <span className="stair-front" />
                <span className="stair-side" />
              </div>
            </li>
            <li className="hero-step hero-step-3">
              <div className="hero-step-card">
                <span className="step-num">3</span>
                <div>
                  <strong>逐级过关</strong>
                  <p>左侧单元目录，右侧一页一页看讲解、做小测</p>
                </div>
              </div>
              <div className="stair-block" aria-hidden="true">
                <span className="stair-top" />
                <span className="stair-front" />
                <span className="stair-side" />
              </div>
            </li>
          </ol>
        </div>
      </section>

      <section className="plan-card">
        <div className="plan-card-head">
          <div>
            <h2>开始一份学习计划</h2>
            {step === 0 ? (
              <p className="muted">
                点一个小气泡选择方向，或者点下面的大气泡，直接输入你自己的目标名称。
              </p>
            ) : (
              <p className="muted">
                再告诉拾级你想学到什么程度、现在的基础如何，它会据此拆出适合你的台阶。
              </p>
            )}
          </div>
          <button type="button" className="btn btn-ghost" onClick={fillSample} disabled={busy}>
            填入示例
          </button>
        </div>

        {step === 0 ? (
          <form onSubmit={confirmTitle} className="plan-form">
            <div className="bubble-pool">
              <div className="bubble-cloud" aria-label="候选学习目标">
                {BUBBLES.map((b) => {
                  const style = {
                    "--x": `${b.x}%`,
                    "--y": `${b.y}%`,
                    "--dx": `${b.dx}px`,
                    "--dy": `${b.dy}px`,
                    "--dur": `${b.dur}s`,
                    "--delay": `${b.delay}s`,
                    "--tilt": `${b.tilt}deg`,
                    "--rot": `${b.rot}deg`,
                  } as CSSProperties;
                  const selected = jobTitle.trim() === b.name;
                  return (
                    <button
                      key={b.name}
                      type="button"
                      className={
                        "bubble bubble-" +
                        b.size +
                        (b.tone ? " tone-" + b.tone : "") +
                        (selected ? " selected" : "")
                      }
                      style={style}
                      onClick={() => {
                        setJobTitle(b.name);
                        setErr("");
                      }}
                    >
                      {b.name}
                    </button>
                  );
                })}
              </div>

              <label
                className={
                  "goal-bubble" +
                  (titleFocused ? " is-focused" : "") +
                  (jobTitle.trim() ? " has-value" : "")
                }
              >
                <span className="goal-bubble-label">
                  {jobTitle.trim() ? "当前目标 · 点气泡可修改" : "自定义目标 · 点气泡输入"}
                </span>
                <input
                  className="goal-bubble-input"
                  data-testid="job-title-input"
                  aria-label="输入学习目标名称"
                  placeholder="点一下我，输入你自己的学习目标…"
                  value={jobTitle}
                  maxLength={80}
                  disabled={busy}
                  onFocus={() => setTitleFocused(true)}
                  onBlur={() => setTitleFocused(false)}
                  onChange={(e) => {
                    setJobTitle(e.target.value);
                    setErr("");
                  }}
                />
                <span className="goal-bubble-count">{jobTitle.length}/80</span>
              </label>
            </div>

            {err && (
              <div className="alert alert-error" role="alert">
                <span>{err}</span>
              </div>
            )}

            <div className="plan-actions">
              <button type="submit" className="btn btn-primary btn-lg" data-testid="confirm-job-title" disabled={busy}>
                确定目标，下一步 →
              </button>
              {jobTitle.trim() && <span className="muted">已选目标：{jobTitle.trim()}</span>}
            </div>
          </form>
        ) : (
          <form onSubmit={submit} className="plan-form">
            <div className="chosen-target">
              <div>
                <span className="eyebrow">已选目标</span>
                <h3>{jobTitle.trim()}</h3>
              </div>
              <button
                type="button"
                className="btn btn-ghost btn-small"
                onClick={() => {
                  setStep(0);
                  setErr("");
                }}
                disabled={busy}
                data-testid="change-job-title"
              >
                更换目标
              </button>
            </div>

            <div className="plan-fields">
            <label className="form-field">
              <span className="field-label">学习目标描述</span>
              <span className="field-hint">你想学会什么、想做到什么程度或做出什么成果？也可以直接粘贴岗位 JD 原文</span>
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
              <span className="field-hint">现在的起点是什么：会什么、没接触过什么、每周大概能投入多少时间</span>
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

            <div className="desc-total">
              两项合计约 {combinedLength} 字（后端要求合成的描述 10–4000 字）
            </div>

            {err && (
              <div className="alert alert-error" role="alert">
                <span>{err}</span>
                {err.includes("AI 生成") && (
                  <button type="button" className="btn btn-small btn-ghost" onClick={() => submit()} disabled={busy}>
                    重新生成
                  </button>
                )}
              </div>
            )}

            <div className="plan-actions">
              <button type="submit" className="btn btn-primary btn-lg" data-testid="submit-job" disabled={busy}>
                {busy ? "AI 正在拆解目标…" : "生成我的学习台阶 →"}
              </button>
              {busy && <span className="muted">正在调用 AI 生成技能树，通常需要 3—10 秒，请不要关闭页面。</span>}
            </div>
          </form>
        )}
      </section>

      <section className="history-section" id="recent">
        <div className="section-head">
          <div>
            <h2>最近学习</h2>
            <p className="muted">刚刚学过的技能，点一下就能接着学或复习。</p>
          </div>
          <div className="row-gap">
            {last && (
              <Link to={`/courses/${last}`} className="btn btn-ghost" data-testid="continue-last">
                继续上次学习 →
              </Link>
            )}
            <Link to="/history" className="btn btn-primary" data-testid="view-all-history">
              查看全部学习记录 →
            </Link>
          </div>
        </div>

        {history.length === 0 ? (
          <div className="empty-card">
            <p>还没有学习记录。</p>
            <p className="muted">生成技能树并点开一项技能学习后，这里会自动出现最近学过的内容。</p>
          </div>
        ) : (
          <ul className="history-list">
            {history.slice(0, 3).map((item) => (
              <li key={item.courseId} className="history-item">
                <div className="history-main">
                  <span className="badge badge-primary">{item.jobTitle || "学习计划"}</span>
                  <h3>{item.skillName}</h3>
                  <p className="muted">最近学习：{formatVisitTime(item.visitedAt)}</p>
                </div>
                <div className="history-actions">
                  <Link className="btn btn-primary" to={`/courses/${item.courseId}`}>
                    继续 / 复习
                  </Link>
                </div>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}