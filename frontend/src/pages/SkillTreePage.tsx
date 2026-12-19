import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { ApiError, createCourse, getProject } from "../api/client";
import { getCompletedSkillIds, recordCourseVisit } from "../api/history";
import type { Project, SkillNode } from "../api/types";

interface Edge {
  key: string;
  path: string;
}

/** 把折线点集转成带圆角的 SVG 路径，避免长箭头直角生硬。 */
function roundedPath(points: { x: number; y: number }[], radius = 10): string {
  if (points.length === 0) return "";
  if (points.length === 1) return `M ${points[0].x} ${points[0].y}`;
  let d = `M ${points[0].x} ${points[0].y}`;
  for (let i = 1; i < points.length - 1; i++) {
    const prev = points[i - 1];
    const cur = points[i];
    const next = points[i + 1];
    const len1 = Math.hypot(cur.x - prev.x, cur.y - prev.y);
    const len2 = Math.hypot(next.x - cur.x, next.y - cur.y);
    const r = Math.min(radius, len1 / 2, len2 / 2);
    if (r <= 0) {
      d += ` L ${cur.x} ${cur.y}`;
      continue;
    }
    const p1 = { x: cur.x + ((prev.x - cur.x) / len1) * r, y: cur.y + ((prev.y - cur.y) / len1) * r };
    const p2 = { x: cur.x + ((next.x - cur.x) / len2) * r, y: cur.y + ((next.y - cur.y) / len2) * r };
    d += ` L ${p1.x} ${p1.y} Q ${cur.x} ${cur.y} ${p2.x} ${p2.y}`;
  }
  const last = points[points.length - 1];
  d += ` L ${last.x} ${last.y}`;
  return d;
}

function skillEmoji(name: string, category: string): string {
  const text = name + category;
  if (/react|组件|状态|路由|前端|html|页面/i.test(text)) return "⚛️";
  if (/python|数据|算法|机器学习|人工|模型/i.test(text)) return "🧠";
  if (/linux|命令|进程|权限|文件/i.test(text)) return "🐧";
  if (/游戏|godot|策划|玩法|关卡/i.test(text)) return "🎮";
  if (/英语|单词|词汇|阅读|写作/i.test(text)) return "📖";
  if (/数学|概率|代数|微积分/i.test(text)) return "📐";
  if (/数据库|sql|表结构/i.test(text)) return "🗄️";
  return "🧩";
}

export default function SkillTreePage() {
  const { projectId = "" } = useParams();
  const nav = useNavigate();
  const [project, setProject] = useState<Project | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadErr, setLoadErr] = useState("");
  const [busySkill, setBusySkill] = useState<string | null>(null);
  const [actionErr, setActionErr] = useState("");
  const [completedSkills, setCompletedSkills] = useState<Set<string>>(() => new Set(getCompletedSkillIds(projectId)));

  const innerRef = useRef<HTMLDivElement>(null);
  const cardRefs = useRef<Record<string, HTMLButtonElement | null>>({});
  const [edges, setEdges] = useState<Edge[]>([]);

  const load = useCallback(async () => {
    setLoading(true);
    setLoadErr("");
    try {
      const p = await getProject(projectId);
      setProject(p);
      setCompletedSkills(new Set(getCompletedSkillIds(projectId)));
    } catch (e) {
      setLoadErr(e instanceof ApiError ? e.message : e instanceof Error ? e.message : "加载失败");
    } finally {
      setLoading(false);
    }
  }, [projectId]);

  useEffect(() => {
    load();
  }, [load]);

  const { skills, categories, categoryName, columns, levelOf } = useMemo(() => {
    const nodes = project?.skillTree?.nodes ?? [];
    const byId = new Map<string, SkillNode>();
    const flat: SkillNode[] = [];
    const walk = (n: SkillNode) => {
      byId.set(n.id, n);
      flat.push(n);
      (n.children ?? []).forEach(walk);
    };
    nodes.forEach(walk);
    const skillList = flat.filter((n) => n.kind === "skill");
    const catList = flat.filter((n) => n.kind === "category");
    const catNames = new Map<string, string>();
    for (const s of skillList) {
      catNames.set(s.id, (s.parentId && byId.get(s.parentId)?.name) || "其他");
    }
    // 按前置关系分层：没有前置 = 第 1 阶，其它 = 前置最高阶 + 1
    const lvl = new Map<string, number>();
    const known = new Set(skillList.map((s) => s.id));
    skillList.forEach((s) => lvl.set(s.id, 0));
    for (let pass = 0; pass < skillList.length; pass++) {
      let changed = false;
      for (const s of skillList) {
        let next = 0;
        for (const p of s.prerequisites ?? []) {
          if (known.has(p) && p !== s.id) next = Math.max(next, (lvl.get(p) ?? 0) + 1);
        }
        next = Math.min(next, skillList.length - 1);
        if (next > (lvl.get(s.id) ?? 0)) {
          lvl.set(s.id, next);
          changed = true;
        }
      }
      if (!changed) break;
    }
    const colMap = new Map<number, SkillNode[]>();
    for (const s of skillList) {
      const l = lvl.get(s.id) ?? 0;
      if (!colMap.has(l)) colMap.set(l, []);
      colMap.get(l)!.push(s);
    }
    colMap.forEach((arr) => arr.sort((a, b) => (a.priority ?? 3) - (b.priority ?? 3) || a.name.localeCompare(b.name, "zh")));
    const cols = [...colMap.entries()].sort((a, b) => a[0] - b[0]);
    return {
      skills: skillList,
      categories: catList,
      categoryName: catNames,
      columns: cols,
      levelOf: lvl,
    };
  }, [project]);

  const nameById = useMemo(() => {
    const m = new Map<string, string>();
    skills.forEach((s) => m.set(s.id, s.name));
    return m;
  }, [skills]);

  const measure = useCallback(() => {
    const inner = innerRef.current;
    if (!inner) return;
    const box = inner.getBoundingClientRect();
    const rects = new Map<string, DOMRect>();
    for (const s of skills) {
      const el = cardRefs.current[s.id];
      if (el) rects.set(s.id, el.getBoundingClientRect());
    }
    let maxRight = 0;
    const rowTop = new Map<number, number>();
    const rowBottom = new Map<number, number>();
    for (const s of skills) {
      const r = rects.get(s.id);
      if (!r) continue;
      const lvl = levelOf.get(s.id) ?? 0;
      const top = r.top - box.top;
      const bottom = r.bottom - box.top;
      maxRight = Math.max(maxRight, r.right - box.left);
      rowTop.set(lvl, Math.min(rowTop.get(lvl) ?? Infinity, top));
      rowBottom.set(lvl, Math.max(rowBottom.get(lvl) ?? -Infinity, bottom));
    }
    // 跨层级连线走卡片右侧留白通道，避免穿过中间层的技能卡片
    const laneX = Math.min(box.width - 18, maxRight + 28);
    const next: Edge[] = [];
    for (const s of skills) {
      for (const pid of s.prerequisites ?? []) {
        const a = rects.get(pid);
        const b = rects.get(s.id);
        if (!a || !b || pid === s.id) continue;
        const srcLvl = levelOf.get(pid) ?? 0;
        const dstLvl = levelOf.get(s.id) ?? 0;
        if (dstLvl <= srcLvl) continue;
        const x1 = a.left + a.width / 2 - box.left;
        const y1 = a.bottom - box.top;
        const x2 = b.left + b.width / 2 - box.left;
        const y2 = b.top - box.top;
        let path: string;
        if (dstLvl - srcLvl >= 2) {
          // 跨层的前置关系：先从卡片下方出来，沿右侧留白通道向下，再回到目标卡片顶部
          const yStart = (rowBottom.get(srcLvl) ?? y1) + 22;
          const yEnd = (rowTop.get(dstLvl) ?? y2) - 22;
          path = roundedPath(
            [
              { x: x1, y: y1 },
              { x: x1, y: yStart },
              { x: laneX, y: yStart },
              { x: laneX, y: yEnd },
              { x: x2, y: yEnd },
              { x: x2, y: y2 },
            ],
            14,
          );
        } else {
          // 相邻两层：连线落在两行之间的空白里
          const dy = Math.max(18, (y2 - y1) * 0.42);
          path = `M ${x1} ${y1} C ${x1} ${y1 + dy}, ${x2} ${y2 - dy}, ${x2} ${y2}`;
        }
        next.push({ key: `${pid}->${s.id}`, path });
      }
    }
    setEdges(next);
  }, [skills, levelOf]);

  useLayoutEffect(() => {
    measure();
    const inner = innerRef.current;
    if (!inner) return;
    const ro = new ResizeObserver(() => measure());
    ro.observe(inner);
    window.addEventListener("resize", measure);
    const t = window.setTimeout(measure, 300);
    return () => {
      ro.disconnect();
      window.removeEventListener("resize", measure);
      window.clearTimeout(t);
    };
  }, [measure, project]);

  async function startSkill(skill: SkillNode) {
    if (busySkill || !project) return;
    setBusySkill(skill.id);
    setActionErr("");
    try {
      const course = await createCourse(project.id, skill.id);
      recordCourseVisit({
        courseId: course.id,
        projectId: project.id,
        skillId: skill.id,
        skillName: skill.name,
        jobTitle: project.jobTitle,
      });
      nav(`/courses/${course.id}`);
    } catch (e) {
      setActionErr(e instanceof ApiError ? e.message : e instanceof Error ? e.message : "生成课程失败，请重试");
      setBusySkill(null);
    }
  }

  if (loading) {
    return (
      <div className="state-card">
        <div className="spinner" />
        <p>正在读取你的技能树…</p>
      </div>
    );
  }

  if (loadErr || !project) {
    return (
      <div className="state-card">
        <h2>加载技能树失败</h2>
        <p className="muted">{loadErr || "项目不存在"}</p>
        <div className="row-gap">
          <button type="button" className="btn btn-primary" onClick={load}>
            重试
          </button>
          <Link to="/" className="btn btn-ghost">
            回首页重新规划
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div className="tree-page">
      <Link to="/" className="back-link">
        ← 返回首页 / 重新规划
      </Link>

      <header className="page-head">
        <div>
          <span className="eyebrow">你的学习目标</span>
          <h1>{project.jobTitle}</h1>
          <p className="lead">{project.jobDescription}</p>
        </div>
        <div className="stat-box">
          <span className="stat-medal" aria-hidden="true">
            🏅
          </span>
          <div>
            <span className="stat-num">{categories.length}</span>
            <span className="stat-label">个分类</span>
          </div>
          <div>
            <span className="stat-num">{skills.length}</span>
            <span className="stat-label">项技能</span>
          </div>
        </div>
      </header>

      <section className="graph-section">
        <div className="section-head">
          <div>
            <h2>技能树 · 学习顺序图</h2>
            <p className="muted">
              从上到下就是学习先后：<strong>箭头 ↓</strong> 表示「先学完上面，再学下面」。点击任意技能卡片生成课程。
            </p>
          </div>
          <span className="legend">
            <span className="legend-line" /> 前置 ↓ 后续
          </span>
        </div>

        {actionErr && <div className="alert alert-error">{actionErr}</div>}

        {skills.length === 0 ? (
          <div className="empty-card">这棵技能树里还没有可学习的技能。</div>
        ) : (
          <div className="graph-scroll">
            <div className="graph-inner" ref={innerRef} data-testid="skill-tree-graph">
              <svg className="graph-svg" aria-hidden="true">
                <defs>
                  <marker id="tree-arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
                    <path d="M 0 0 L 10 5 L 0 10 z" fill="#0f766e" />
                  </marker>
                </defs>
                {edges.map((e) => (
                  <path key={e.key} d={e.path} className="graph-edge" markerEnd="url(#tree-arrow)" />
                ))}
              </svg>

              <div className="graph-columns">
                {columns.map(([lvl, items]) => (
                  <div className="graph-col" key={lvl}>
                    <div className="graph-col-title">{lvl === 0 ? "第 1 阶 · 先学" : `第 ${lvl + 1} 阶`}</div>
                    <div className="graph-col-stack">
                      {items.map((s) => {
                        const prereqNames = (s.prerequisites ?? [])
                          .filter((p) => p !== s.id && nameById.has(p))
                          .map((p) => nameById.get(p));
                        const done = completedSkills.has(s.id);
                        return (
                          <button
                            key={s.id}
                            type="button"
                            ref={(el) => {
                              cardRefs.current[s.id] = el;
                            }}
                            className={
                              "skill-card" +
                              (done ? " is-done" : "") +
                              (busySkill === s.id ? " is-busy" : "")
                            }
                            disabled={busySkill !== null}
                            onClick={() => startSkill(s)}
                          >
                            <span className="skill-card-top">
                              <span className="skill-card-icon" aria-hidden="true">
                                {skillEmoji(s.name, categoryName.get(s.id) ?? "")}
                              </span>
                              <span className="skill-card-cat">{categoryName.get(s.id) ?? "技能"}</span>
                              {done && <span className="skill-card-done">✓ 已完成</span>}
                            </span>
                            <span className="skill-card-name">{s.name}</span>
                            {s.description && <span className="skill-card-desc">{s.description}</span>}
                            {prereqNames.length > 0 && (
                              <span className="skill-card-prereq">前置：{prereqNames.join("、")}</span>
                            )}
                            <span className="skill-card-cta">
                              {busySkill === s.id ? "正在生成课程…" : done ? "复习 →" : "开始学习 →"}
                            </span>
                          </button>
                        );
                      })}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}
      </section>

      {skills.length > 0 && (
        <p className="muted tree-footnote">
          共 {skills.length} 项技能。每项技能对应一门课程，包含若干按序解锁的单元；课程内容由 AI 生成并校验通过后保存，下次进入可直接续学或复习。
        </p>
      )}
    </div>
  );
}