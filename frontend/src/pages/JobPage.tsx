import { useEffect, useRef, useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { ApiError, createProject, lastCourseId } from "../api/client";

const tasks = {
  skill: {
    label: "学一项技能",
    title: "例如：用 React 做一个作品集",
    prompt: "写下你已有的基础，以及想学到什么程度。",
  },
  job: {
    label: "准备求职",
    title: "例如：准备 Linux 运维实习",
    prompt: "贴上岗位描述，或写下想重点准备的内容。",
  },
  project: {
    label: "完成一个项目",
    title: "例如：做一个个人记账看板",
    prompt: "描述你想做出的成品、目前的进度和可用时间。",
  },
} as const;

type Task = keyof typeof tasks;

const taskOptions = Object.entries(tasks) as [Task, (typeof tasks)[Task]][];

const examplePlans = [
  {
    task: "skill",
    title: "用 React 做一个作品集",
    goal: "我会 HTML 和 CSS，想学会 React 的组件、状态和路由，最后做出一个能对外展示的个人作品集。",
    steps: ["搭出页面和基础组件", "加入状态与路由", "完成作品展示页"],
  },
  {
    task: "job",
    title: "准备 Linux 运维实习",
    goal: "应聘 Linux 运维实习生，岗位要求维护服务器、排查基础故障、编写 Shell 脚本，并熟悉文件权限、进程管理和日志。",
    steps: ["掌握文件与权限", "排查进程和日志", "用 Shell 自动化常见操作"],
  },
  {
    task: "project",
    title: "做一个个人记账看板",
    goal: "我会基础 JavaScript，希望四周内做出一个记账看板，可以记录收支、按月查看分类统计，并在移动端使用。",
    steps: ["整理收支记录", "做出分类和统计", "适配移动端并验收"],
  },
] as const;

type ExamplePlan = (typeof examplePlans)[number];

export default function JobPage() {
  const navigate = useNavigate();
  const [task, setTask] = useState<Task>("skill");
  const [title, setTitle] = useState("");
  const [goal, setGoal] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [canRetry, setCanRetry] = useState(false);
  const [preview, setPreview] = useState<ExamplePlan | null>(null);
  const submission = useRef(false);
  const dialog = useRef<HTMLDialogElement>(null);
  const goalInput = useRef<HTMLTextAreaElement>(null);
  const last = lastCourseId();

  useEffect(() => {
    if (preview && dialog.current && !dialog.current.open) dialog.current.showModal();
  }, [preview]);

  function fillGoal(plan: ExamplePlan) {
    setTask(plan.task);
    setTitle(plan.title);
    setGoal(plan.goal);
    setError("");
    setCanRetry(false);
  }

  function usePlan(plan: ExamplePlan) {
    fillGoal(plan);
    dialog.current?.close();
    requestAnimationFrame(() => {
      goalInput.current?.focus({ preventScroll: true });
      document.getElementById("goal-form")?.scrollIntoView({ block: "start" });
    });
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (submission.current) return;

    const cleanTitle = title.trim();
    const cleanGoal = goal.trim();
    setCanRetry(false);
    if (!cleanTitle || cleanGoal.length < 10) {
      setError("请填写目标名称，并用至少 10 个字描述你的目标。");
      return;
    }

    submission.current = true;
    setBusy(true);
    setError("");
    try {
      const project = await createProject(cleanTitle, cleanGoal);
      navigate(`/projects/${project.id}`);
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : "生成失败，请重试。");
      setCanRetry(failure instanceof ApiError && failure.code === "AI_FORMAT_INVALID");
    } finally {
      submission.current = false;
      setBusy(false);
    }
  }

  return (
    <div className="home-page">
      <section className="home-hero" aria-labelledby="home-title">
        <div className="home-intro">
          <div className="home-intro-copy">
            <h1 id="home-title" className="home-title">
              把目标，<span>拆成台阶。</span>
            </h1>
            <p className="home-lead">写下目标，生成逐级学习的计划。</p>
          </div>
          <p className="home-inscription" aria-hidden="true">拾级聚足，连步以上</p>
        </div>

        <div className="home-workspace">
          <form id="goal-form" onSubmit={submit} className="goal-form" aria-busy={busy}>
            <h2 className="goal-heading">开始一份学习计划</h2>
            <fieldset className="goal-task" disabled={busy}>
              <legend className="sr-only">选择学习任务</legend>
              <div className="task-options" data-task={task}>
                {taskOptions.map(([id, option]) => (
                  <label className="task-choice" key={id}>
                    <input
                      type="radio"
                      name="learning-task"
                      className="sr-only"
                      checked={task === id}
                      onChange={() => setTask(id)}
                    />
                    <span>{option.label}</span>
                  </label>
                ))}
              </div>
            </fieldset>

            <label className="goal-label">
              <span>目标名称</span>
              <input
                data-testid="job-title-input"
                className="field"
                placeholder={tasks[task].title}
                value={title}
                onChange={(event) => setTitle(event.target.value)}
                required
                disabled={busy}
                maxLength={80}
              />
            </label>

            <label className="goal-label">
              <span>{task === "job" ? "岗位描述或求职目标" : "你想达到什么目标？"}</span>
              <textarea
                ref={goalInput}
                data-testid="job-jd-input"
                className="field goal-textarea"
                placeholder={tasks[task].prompt}
                value={goal}
                onChange={(event) => setGoal(event.target.value)}
                required
                disabled={busy}
                minLength={10}
                maxLength={4000}
                rows={3}
              />
            </label>

            {error && (
              <div data-testid="error-banner" className="status-message status-message--error" role="alert">
                {error}
              </div>
            )}
            <div className="goal-actions">
              <button
                type="submit"
                data-testid="submit-job"
                className="btn home-submit"
                disabled={busy}
              >
                {busy ? "正在生成…" : canRetry ? "重新生成" : "拆成台阶"}
                {!busy && <span className="arrow-icon" aria-hidden="true" />}
              </button>
              <button
                type="button"
                className="text-action"
                disabled={busy}
                onClick={() => {
                  const example = examplePlans.find((plan) => plan.task === task);
                  if (example) fillGoal(example);
                }}
              >
                填入示例
              </button>
            </div>
          </form>
        </div>
      </section>

      {last && (
        <Link className="resume-card" data-testid="continue-last" to={`/courses/${last}`}>
          <span className="resume-mark" aria-hidden="true" />
          <span>继续上次学习</span>
          <span className="arrow-icon" aria-hidden="true" />
        </Link>
      )}

      <section id="shared-plans" className="shared-plans" aria-labelledby="shared-title">
        <div className="shared-heading">
          <h2 id="shared-title" tabIndex={-1}>大家分享的计划</h2>
          <p>查看示例，再改成适合自己的目标。</p>
        </div>
        <div className="shared-grid">
          {examplePlans.map((plan) => (
            <article className="plan-card" data-task={plan.task} key={plan.title}>
              <div className="plan-meta">
                <span className="plan-category">{tasks[plan.task].label}</span>
                <span>{plan.steps.length} 个阶段</span>
              </div>
              <h3>{plan.title}</h3>
              <p>{plan.goal}</p>
              <button
                className="text-action"
                type="button"
                aria-label={`查看计划：${plan.title}`}
                onClick={() => setPreview(plan)}
              >
                查看计划 <span className="arrow-icon" aria-hidden="true" />
              </button>
            </article>
          ))}
        </div>
      </section>

      {preview && (
        <dialog ref={dialog} className="plan-dialog" aria-labelledby="preview-title" onClose={() => setPreview(null)}>
          <div className="plan-dialog-inner">
            <span className="plan-category">{tasks[preview.task].label} · 示例</span>
            <h2 id="preview-title">{preview.title}</h2>
            <p>{preview.goal}</p>
            <ol className="preview-steps">
              {preview.steps.map((step) => <li key={step}>{step}</li>)}
            </ol>
            <div className="goal-actions">
              <button className="btn" type="button" onClick={() => usePlan(preview)} disabled={busy}>
                用这个目标开始
              </button>
              <button className="btn-ghost" type="button" onClick={() => dialog.current?.close()}>
                关闭
              </button>
            </div>
          </div>
        </dialog>
      )}
    </div>
  );
}
