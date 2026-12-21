/**
 * 离线假后端：形状与 docs/模块交接与接口定义.md 完全一致。
 * A 在 B/C 的接口没好之前，用它把页面和交互写完；联调时把 VITE_USE_MOCK 关掉即可。
 */
import type {
  Achievements, CreateProjectIn, LearningStats, PlanTemplate, Answer, AttemptResult, AuthSession, AuthUser, CompleteResult, Component, ComponentCompleteResult,
  Course, Lesson, MergeGuestResult, Project, Progress, Question,
  ReviewAnswer, ReviewAttemptResult, ReviewQuestion, ReviewQuestionsResult,
  SkillNode, UnitItem, UnitStatus,
} from "./types";

const seedSkillTree = (): SkillNode[] => [
  {
    id: "cat_01", kind: "category", name: "Linux 基础", description: "", parentId: null,
    prerequisites: [], jobRelevance: "", priority: 3, children: [
      {
        id: "skill_01_01", kind: "skill", name: "文件权限与用户管理",
        description: "能读懂权限串、会改归属与权限", parentId: "cat_01", children: [],
        prerequisites: [], jobRelevance: "JD 要求日常维护服务器", priority: 1,
      },
      {
        id: "skill_01_02", kind: "skill", name: "常用命令与文本处理",
        description: "ls/grep/awk 组合查日志", parentId: "cat_01", children: [],
        prerequisites: ["skill_01_01"], jobRelevance: "JD 要求基础故障排查", priority: 2,
      },
    ],
  },
  {
    id: "cat_02", kind: "category", name: "自动化", description: "", parentId: null,
    prerequisites: [], jobRelevance: "", priority: 3, children: [
      {
        id: "skill_02_01", kind: "skill", name: "Shell 脚本", description: "写能复用的巡检脚本",
        parentId: "cat_02", children: [], prerequisites: ["skill_01_02"],
        jobRelevance: "JD 要求脚本自动化", priority: 2,
      },
    ],
  },
];

const UNIT_TITLES = ["看懂 rwx 权限串", "用 chmod 改权限", "排查「为什么我改不了」"];

const seedUnits = (): UnitItem[] =>
  UNIT_TITLES.map((title, i) => ({
    unitId: `u0${i + 1}`,
    title,
    order: i + 1,
    learningObjectives: [`能${title.replace(/^看懂|^用|^排查/, "")}的第一条目标`, "能在真实目录里验证"],
    scope: ["r/w/x", "属主/属组/其他人"],
    estimatedMinutes: 20 + i * 5,
    status: "not_started" as UnitStatus,
    bestScore: null,
  }));

const QUESTIONS: Question[] = [
  {
    questionId: "q_01", type: "single_choice", difficulty: "easy",
    prompt: "`app.log` 的权限是 -rw-r--r--，属组（group）能做什么？",
    options: [{ id: "A", text: "读写执行" }, { id: "B", text: "只读" }, { id: "C", text: "什么都不能做" }, { id: "D", text: "只能执行" }],
    blankCount: 0, knowledgePoints: ["权限串三段"],
  },
  {
    questionId: "q_02", type: "multiple_choice", difficulty: "medium",
    prompt: "下列哪些写法能让文件变成「属主可读写执行、其他人只读」？",
    options: [{ id: "A", text: "chmod 744 file" }, { id: "B", text: "chmod 755 file" },
      { id: "C", text: "chmod u=rwx,go=r file" }, { id: "D", text: "chmod 644 file" }],
    blankCount: 0, knowledgePoints: ["chmod 数值法", "chmod 符号法"],
  },
  {
    questionId: "q_03", type: "fill_blank", difficulty: "medium",
    prompt: "要让 `ls` 显示隐藏文件，参数是 ____（一个短参数）",
    options: [], blankCount: 1, knowledgePoints: ["常用参数"],
  },
];

const ANSWERS: Record<string, string[]> = { q_01: ["B"], q_02: ["A", "C"], q_03: ["-a"] };
const EXPLAIN: Record<string, string> = {
  q_01: "group 段是第二个 r--，只有读。",
  q_02: "744 与 u=rwx,go=r 等价；755 给了属组和他人执行位。",
  q_03: "-a 是 --all 的短参数。",
};

const PASS_SCORE = 80;

const projects = new Map<string, Project>();
const courses = new Map<string, Course>();
const lessons = new Map<string, Lesson>(); // key = `${courseId}:${unitId}`
const states = new Map<string, Record<string, UnitStatus>>();
const scores = new Map<string, number>();

const uid = (prefix: string) => `${prefix}_${Math.random().toString(36).slice(2, 8)}`;
const now = () => new Date().toISOString().replace(/\.\d{3}Z$/, "Z");
const key = (courseId: string, unitId: string) => `${courseId}:${unitId}`;

// ---------- 离线 mock 登录（仅 VITE_USE_MOCK=true 时使用） ----------

const MOCK_ACCOUNTS_KEY = "stepwise.mockAccounts";
const MOCK_SESSION_KEY = "stepwise.mockSession";

type MockAccount = { username: string; password: string; user: AuthUser };

function readMockAccounts(): MockAccount[] {
  try {
    const raw = localStorage.getItem(MOCK_ACCOUNTS_KEY);
    const list = raw ? JSON.parse(raw) : [];
    return Array.isArray(list) ? (list as MockAccount[]) : [];
  } catch {
    return [];
  }
}

function mockAuthError(code: string, message: string): Error {
  const err = new Error(message) as Error & { code?: string };
  err.code = code;
  return err;
}

export async function mockRegister(username: string, password: string): Promise<AuthSession> {
  const name = username.trim();
  if (name.length < 3 || name.length > 24) {
    throw mockAuthError("VALIDATION_FAILED", "用户名需为 3—24 个字符");
  }
  if (/\s/.test(name) || !/^[\w\u4e00-\u9fff-]+$/.test(name)) {
    throw mockAuthError("VALIDATION_FAILED", "用户名只能包含中英文、数字、下划线和连字符");
  }
  if (password.length < 6 || password.length > 72 || /\s/.test(password)) {
    throw mockAuthError("VALIDATION_FAILED", "密码需为 6—72 个字符且不能包含空白");
  }
  const accounts = readMockAccounts();
  if (accounts.some((a) => a.username === name)) {
    throw mockAuthError("USERNAME_TAKEN", "这个用户名已经被注册了");
  }
  const user: AuthUser = { id: uid("user"), username: name, createdAt: now() };
  accounts.push({ username: name, password, user });
  localStorage.setItem(MOCK_ACCOUNTS_KEY, JSON.stringify(accounts));
  const session: AuthSession = { token: `mock_${crypto.randomUUID()}`, user };
  localStorage.setItem(MOCK_SESSION_KEY, JSON.stringify(session));
  return session;
}

export async function mockLogin(username: string, password: string): Promise<AuthSession> {
  const name = username.trim();
  const account = readMockAccounts().find((a) => a.username === name && a.password === password);
  if (!account) {
    throw mockAuthError("INVALID_CREDENTIALS", "用户名或密码错误");
  }
  const session: AuthSession = { token: `mock_${crypto.randomUUID()}`, user: account.user };
  localStorage.setItem(MOCK_SESSION_KEY, JSON.stringify(session));
  return session;
}

export async function mockLogout(): Promise<void> {
  localStorage.removeItem(MOCK_SESSION_KEY);
}

export async function mockMe(): Promise<AuthUser> {
  try {
    const raw = localStorage.getItem(MOCK_SESSION_KEY);
    const session = raw ? (JSON.parse(raw) as AuthSession) : null;
    if (!session?.user) throw new Error("未登录");
    return session.user;
  } catch {
    throw mockAuthError("AUTH_TOKEN_INVALID", "登录已失效，请重新登录");
  }
}

export async function mockMergeGuest(_guestUserId: string): Promise<MergeGuestResult> {
  return { mergedProjects: projects.size, mergedCourses: courses.size };
}

export const templates: PlanTemplate[] = [{
  id: "linux_demo", title: "Linux 入门", description: "学习 Linux 文件权限与进程管理。",
  category: "计算机", recommendedWeeks: 4, usageCount: 0,
}];

export async function createProject({ userInput, templateId }: CreateProjectIn): Promise<Project> {
  const template = templates.find((t) => t.id === templateId);
  const jobDescription = [template?.description, userInput].filter(Boolean).join("\n");
  const jobTitle = template?.title ?? Array.from(jobDescription).slice(0, 24).join("");
  const created = now();
  const project: Project = {
    id: uid("proj"), jobTitle, jobDescription, status: "ready",
    createdAt: created, generatedAt: created, skillTree: { treeId: uid("tree"), nodes: seedSkillTree() },
    progressPercent: 0, completed: false, lastAccessedAt: created,
    expiresAt: new Date(Date.now() + 3 * 86400000).toISOString().replace(/\.\d{3}Z$/, "Z"),
  };
  projects.set(project.id, project);
  return project;
}

export async function listProjects(): Promise<Project[]> {
  return [...projects.values()].reverse();
}

export async function getProject(projectId: string): Promise<Project> {
  const p = projects.get(projectId);
  if (!p) throw new Error("项目不存在（mock 数据只存在当前页面会话里，刷新会丢）");
  return p;
}

export async function deleteProject(projectId: string): Promise<{ ok: boolean; projectId: string }> {
  if (!projects.has(projectId)) throw new Error("项目不存在");
  projects.delete(projectId);
  return { ok: true, projectId };
}

export async function createCourse(projectId: string, skillId: string): Promise<Course> {
  const project = projects.get(projectId);
  const skill = project?.skillTree?.nodes.flatMap((n) => n.children).find((n) => n.id === skillId);
  const existing = [...courses.values()].find((c) => c.projectId === projectId && c.skillId === skillId);
  if (existing) return existing;

  const units = seedUnits();
  const course: Course = {
    id: uid("course"), projectId, skillId, skillName: skill?.name ?? "未知技能",
    courseVersion: 1, status: "ready", createdAt: now(), units,
    progress: { totalUnits: units.length, completedUnits: 0, currentUnitId: units[0]?.unitId ?? null, percent: 0 },
  };
  courses.set(course.id, course);
  return course;
}

export async function getCourse(courseId: string): Promise<Course> {
  const c = courses.get(courseId);
  if (!c) throw new Error("课程不存在");
  return refresh(c);
}

export async function getLesson(courseId: string, unitId: string): Promise<Lesson> {
  const k = key(courseId, unitId);
  const cached = lessons.get(k);
  if (cached) return withStates(courseId, unitId, cached);

  const course = courses.get(courseId);
  const unit = course?.units.find((u) => u.unitId === unitId);
  const components: Component[] = [
    {
      componentId: "comp_01", type: "lesson", title: "三段权限串", required: true,
      state: "not_started",
      body: `## ${unit?.title ?? "本单元"}\n\n权限串共 **10 位**：第 1 位是文件类型，后九位分三组，每组 \`r/w/x\`。\n\n- 第 2–4 位：**属主 u**\n- 第 5–7 位：**属组 g**\n- 第 8–10 位：**其他人 o**\n\n> 记住顺序：先看类型，再按 u / g / o 三组读。`,
      resource: {
        title: "Linux 文件权限详解 - 菜鸟教程",
        url: "https://www.runoob.com/linux/linux-file-permissions.html",
      },
      passScore: null, allowRetry: null, questions: null,
    },
    {
      componentId: "comp_02", type: "example", title: "看一个真实目录", required: true,
      state: "not_started",
      body: "## 看一个真实目录\n\n```bash\n-rw-r--r-- 1 root root 1024 Dec 17 09:00 app.log\n```\n\n属主 **root** 可读写，属组 root 与他人只读。所以 www-data 只能读，*不能改*。",
      resource: {
        title: "chmod 命令 - GNU Coreutils 手册",
        url: "https://www.gnu.org/software/coreutils/manual/html_node/chmod-invocation.html",
      },
      passScore: null, allowRetry: null, questions: null,
    },
    {
      componentId: "comp_03", type: "quiz", title: "小试", required: true, state: "not_started",
      body: null, resource: null, passScore: PASS_SCORE, allowRetry: true, questions: QUESTIONS,
    },
  ];
  const lesson: Lesson = {
    courseId, unitId, unitTitle: unit?.title ?? "", lessonVersion: 1,
    components, generatedAt: now(),
  };
  lessons.set(k, lesson);
  return withStates(courseId, unitId, lesson);
}

function withStates(courseId: string, unitId: string, lesson: Lesson): Lesson {
  const st = states.get(key(courseId, unitId)) ?? {};
  return { ...lesson, components: lesson.components.map((c) => ({ ...c, state: st[c.componentId] ?? "not_started" })) };
}

export async function completeComponent(
  courseId: string, unitId: string, componentId: string,
): Promise<ComponentCompleteResult> {
  const lesson = lessons.get(key(courseId, unitId));
  const comp = lesson?.components.find((c) => c.componentId === componentId);
  if (!comp) throw new Error("组件不存在");
  if (comp.type === "quiz") throw new Error("测验必须交卷完成");
  const st = states.get(key(courseId, unitId)) ?? {};
  st[componentId] = "completed";
  states.set(key(courseId, unitId), st);
  markInProgress(courseId, unitId);
  const next = lesson!.components.find((c) => st[c.componentId] !== "completed");
  return { componentId, state: "completed", unitStatus: "in_progress", currentComponentId: next?.componentId ?? null };
}

export async function submitAttempt(courseId: string, unitId: string, answers: Answer[]): Promise<AttemptResult> {
  const results = QUESTIONS.map((q) => {
    const mine = answers.find((a) => a.questionId === q.questionId);
    const given = q.type === "fill_blank"
      ? [(mine?.text ?? "").trim().toLowerCase().replace(/\s+/g, " ")]
      : [...(mine?.selectedOptionIds ?? [])].sort();
    const right = [...ANSWERS[q.questionId]].sort();
    return {
      questionId: q.questionId,
      correct: given.length === right.length && given.every((v, i) => v === right[i]),
      correctAnswer: ANSWERS[q.questionId],
      explanation: EXPLAIN[q.questionId] ?? "",
    };
  });
  const score = Math.round((results.filter((r) => r.correct).length / results.length) * 100);
  const passed = score >= PASS_SCORE;
  const best = Math.max(scores.get(key(courseId, unitId)) ?? 0, score);
  scores.set(key(courseId, unitId), best);
  if (passed) {
    const st = states.get(key(courseId, unitId)) ?? {};
    st.comp_03 = "completed";
    states.set(key(courseId, unitId), st);
    markInProgress(courseId, unitId);
  }
  return { unitId, score, passScore: PASS_SCORE, passed, results, bestScore: best, unitStatus: passed ? "in_progress" : "not_started" };
}

export async function completeUnit(courseId: string, unitId: string): Promise<CompleteResult> {
  const course = courses.get(courseId)!;
  const st = states.get(key(courseId, unitId)) ?? {};
  if ((scores.get(key(courseId, unitId)) ?? 0) < PASS_SCORE) {
    throw new Error("小试没过，得 80 分才踏上一级");
  }
  if (st.comp_01 !== "completed" || st.comp_02 !== "completed") {
    throw new Error("还有必做内容没看完");
  }
  const unit = course.units.find((u) => u.unitId === unitId)!;
  const previous = await mockAchievements();
  unit.status = "completed";
  unit.bestScore = scores.get(key(courseId, unitId)) ?? null;
  const refreshed = refresh(course);
  return {
    unitId, unitStatus: "completed", completedAt: now(),
    nextUnitId: refreshed.progress.currentUnitId,
    courseProgress: refreshed.progress,
    unlockedTitles: (await mockAchievements()).items.filter(a=>a.unlocked && !previous.items.some(b=>b.id===a.id && b.unlocked)).map(a=>a.title),
    skillCompleted: refreshed.progress.completedUnits === refreshed.progress.totalUnits,
  };
}

export async function getProgress(courseId: string): Promise<Progress> {
  const c = refresh(courses.get(courseId)!);
  return {
    courseId, courseVersion: c.courseVersion, currentUnitId: c.progress.currentUnitId,
    percent: c.progress.percent,
    units: c.units.map((u) => ({ unitId: u.unitId, status: u.status, bestScore: u.bestScore })),
  };
}

const reviewStore = new Map<string, { projectId: string; question: Question; unitTitle: string }>();
const reviewAnswers = new Map<string, ReviewAnswer>();
const reviewScores: number[] = [];

export async function getReviewQuestions(projectId: string, count = 5): Promise<ReviewQuestionsResult> {
  if (!projects.has(projectId)) throw new Error("找不到这条学习路径，或它已被归档");
  const picked = QUESTIONS.slice(0, Math.max(1, Math.min(count, QUESTIONS.length)));
  const items: ReviewQuestion[] = picked.map((q, i) => {
    const reviewItemId = uid("rev");
    reviewStore.set(reviewItemId, { projectId, question: q, unitTitle: UNIT_TITLES[i] ?? "复习单元" });
    return {
      reviewItemId, questionId: q.questionId, courseId: "mock_course", unitId: `u0${i + 1}`,
      unitTitle: UNIT_TITLES[i] ?? "复习单元", type: q.type, difficulty: q.difficulty,
      prompt: q.prompt, options: q.options, blankCount: q.blankCount, knowledgePoints: q.knowledgePoints,
    };
  });
  return { items, available: QUESTIONS.length };
}

export async function submitReviewAttempt(projectId: string, answers: ReviewAnswer[]): Promise<ReviewAttemptResult> {
  const results = answers.map((a) => {
    const stored = reviewStore.get(a.reviewItemId);
    if (!stored) throw new Error("复习题已失效，请重新抽题");
    if (stored.projectId !== projectId) throw new Error("复习题不属于当前学习路径，请重新抽取");
    reviewAnswers.set(a.reviewItemId, a);
    const q = stored.question;
    const given = q.type === "fill_blank"
      ? [(a.text ?? "").trim().toLowerCase().replace(/\s+/g, " ")]
      : [...a.selectedOptionIds].sort();
    const right = [...ANSWERS[q.questionId]].sort();
    const correct = given.length === right.length && given.every((v, i) => v === right[i]);
    return {
      reviewItemId: a.reviewItemId, questionId: q.questionId, courseId: "mock_course",
      unitId: "", unitTitle: stored.unitTitle, correct,
      correctAnswer: ANSWERS[q.questionId], explanation: EXPLAIN[q.questionId] ?? "",
    };
  });
  const correct = results.filter((r) => r.correct).length;
  const total = results.length;
  const score = total ? Math.round((correct * 100) / total) : 0;
  const unlockedTitles: string[] = [];
  const reviewedAt = now();
  if (total > 0) {
    if (!earnedAt.has("review_first")) {
      earnedAt.set("review_first", reviewedAt);
      unlockedTitles.push("温故知新");
    }
    if (correct === total && !earnedAt.has("review_perfect")) {
      earnedAt.set("review_perfect", reviewedAt);
      unlockedTitles.push("复习满分");
    }
    reviewScores.push(score);
  }
  return {
    total, correct, score, results, reviewedAt, unlockedTitles,
  };
}

export async function mockLearningStats(): Promise<LearningStats> {
  return {
    projects: projects.size, courses: courses.size, skillsTotal: courses.size,
    skillsCompleted: [...courses.values()].filter(c=>c.units.length && c.units.every(u=>u.status==="completed")).length,
    unitsTotal: [...courses.values()].reduce((n,c)=>n+c.units.length,0), unitsCompleted: [...courses.values()].reduce((n,c)=>n+c.progress.completedUnits,0), estimatedMinutes: 65, quizAttempts: 2, averageQuizScore: 92,
    reviewAttempts: reviewScores.length,
    averageReviewScore: reviewScores.length
      ? Math.round(reviewScores.reduce((sum, score) => sum + score, 0) / reviewScores.length)
      : null,
    activeDays: 2, currentStreakDays: 2,
    longestStreakDays: 2, lastStudiedAt: now(), recentEvents: [],
  };
}

const earnedAt = new Map<string,string>();
export async function mockAchievements(): Promise<Achievements> {
  const stats = await mockLearningStats();
  const definitions: [string,string,string,string,number,number][] = [
    ["first_project","迈出第一步","创建第一个学习项目","🌱",stats.projects,1],
    ["perfect_quiz","满分小测","小测拿到 100 分","💯",Number([...scores.values()].includes(100)),1],
    ["streak_3","三日不断","连续学习 3 天","🔥",stats.longestStreakDays,3],
    ["active_5","学习习惯初养成","累计学习 5 天","📚",stats.activeDays,5],
    ["review_first","温故知新","完成第一次复习","🔁",stats.reviewAttempts,1],
    ["review_perfect","复习满分","在一次复习中答对全部题目","🎯",Number(earnedAt.has("review_perfect")),1],
  ];
  for (const [kind,values,titles] of [
    ["units",[1,3,5,10,20,50,100],["第一级台阶","步履渐稳","初见山色","十级攀登","穿越山脊","漫步云端","百级登峰"]],
    ["skills",[1,3,5,10],["掌握一技","三峰并立","连越五峰","群峰在望"]]
  ] as const) {
    const unit = kind==="units";
    values.forEach((target,i)=>definitions.push([
      i===0?(unit?"first_unit":"first_skill"):`${kind}_${target}`, titles[i],
      `累计完成 ${target} ${unit?"个学习单元":"项技能"}`,unit?"🪜":"🏅",
      unit?stats.unitsCompleted:stats.skillsCompleted,target
    ]));
  }
  const items = definitions.map(([id,title,description,icon,value,target])=>{
    if(value>=target && !earnedAt.has(id)) earnedAt.set(id,now());
    return {id,title,description,icon,progress:Math.min(value,target),target,unlocked:earnedAt.has(id),unlockedAt:earnedAt.get(id)??null};
  });
  return {items,totalCount:items.length,unlockedCount:items.filter(a=>a.unlocked).length};
}

function markInProgress(courseId: string, unitId: string) {
  const course = courses.get(courseId);
  const unit = course?.units.find((u) => u.unitId === unitId);
  if (unit && unit.status === "not_started") unit.status = "in_progress";
  if (course) refresh(course);
}

function refresh(course: Course): Course {
  const done = course.units.filter((u) => u.status === "completed").length;
  const current = course.units.find((u) => u.status !== "completed")?.unitId ?? null;
  course.progress = {
    totalUnits: course.units.length,
    completedUnits: done,
    currentUnitId: current,
    percent: course.units.length ? Math.round((done / course.units.length) * 100) : 0,
  };
  return course;
}
