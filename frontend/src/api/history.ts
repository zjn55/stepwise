/**
 * 本地学习记录：记录用户进入过的技能课程，用于首页“学习记录”里一键回到复习。
 * 只存定位信息（courseId / skillId / 技能名 / 项目名），学习进度仍以后端为准。
 */
export interface LearningRecord {
  courseId: string;
  projectId: string;
  skillId: string;
  skillName: string;
  jobTitle: string;
  visitedAt: number;
  visitDays?: string[];
}

const KEY = "stepwise.learningHistory";
export const HISTORY_CHANGED = "stepwise:history-changed";

export function localDay(date: Date) {
  return [date.getFullYear(), date.getMonth()+1,date.getDate()].join("-");
}

export function thisWeek() {
  const monday = new Date();
  monday.setDate(monday.getDate() - (monday.getDay()+6)%7);
  return Array.from({length:7}, (_,i) => {
    const day = new Date(monday);
    day.setDate(day.getDate()+i);
    return localDay(day);
  });
}

const MAX_RECORDS = 30;
const COMPLETED_KEY = "stepwise.completedSkills";

/** 记录某项目下已完成的技能（后端项目接口暂未返回技能完成状态，这里先存本地）。 */
function readCompletedMap(): Record<string, string[]> {
  try {
    const raw = localStorage.getItem(COMPLETED_KEY);
    if (!raw) return {};
    const data = JSON.parse(raw);
    return data && typeof data === "object" && !Array.isArray(data) ? (data as Record<string, string[]>) : {};
  } catch {
    return {};
  }
}

export function getCompletedSkillIds(projectId: string): string[] {
  const ids = readCompletedMap()[projectId];
  return Array.isArray(ids) ? ids : [];
}

export function markSkillCompleted(projectId: string, skillId: string): string[] {
  const map = readCompletedMap();
  const old = Array.isArray(map[projectId]) ? map[projectId] : [];
  const next = old.includes(skillId) ? old : [...old, skillId];
  map[projectId] = next;
  try {
    localStorage.setItem(COMPLETED_KEY, JSON.stringify(map));
  } catch {
    /* localStorage 不可用时忽略 */
  }
  return next;
}

export function getLearningHistory(): LearningRecord[] {
  try {
    const raw = localStorage.getItem(KEY);
    if (!raw) return [];
    const list = JSON.parse(raw);
    if (!Array.isArray(list)) return [];
    return (list as LearningRecord[])
      .filter((r) => r && typeof r.courseId === "string")
      .sort((a, b) => b.visitedAt - a.visitedAt);
  } catch {
    return [];
  }
}

export function recordCourseVisit(rec: Omit<LearningRecord, "visitedAt">): LearningRecord[] {
  const list = getLearningHistory();
  const old = list.find((r) => r.courseId === rec.courseId);
  const merged: LearningRecord = {
    ...old,
    ...rec,
    skillName: rec.skillName || old?.skillName || "未命名技能",
    jobTitle: rec.jobTitle || old?.jobTitle || "",
    visitedAt: Date.now(),
    visitDays: [...new Set([...(old?.visitDays ?? []),localDay(new Date())])].slice(-7),
  };
  const next = [merged, ...list.filter((r) => r.courseId !== rec.courseId)].slice(0, MAX_RECORDS);
  try {
    localStorage.setItem(KEY, JSON.stringify(next));
    window.dispatchEvent(new Event(HISTORY_CHANGED));
  } catch {
    /* localStorage 不可用时忽略 */
  }
  return next;
}

export function removeLearningRecord(courseId: string): LearningRecord[] {
  const next = getLearningHistory().filter((r) => r.courseId !== courseId);
  try {
    localStorage.setItem(KEY, JSON.stringify(next));
    window.dispatchEvent(new Event(HISTORY_CHANGED));
  } catch {
    /* ignore */
  }
  return next;
}

export function formatVisitTime(ts: number): string {
  const d = new Date(ts);
  const pad = (n: number) => String(n).padStart(2, "0");
  const now = new Date();
  const sameDay =
    d.getFullYear() === now.getFullYear() && d.getMonth() === now.getMonth() && d.getDate() === now.getDate();
  const hm = `${pad(d.getHours())}:${pad(d.getMinutes())}`;
  return sameDay ? `今天 ${hm}` : `${d.getMonth() + 1}月${d.getDate()}日 ${hm}`;
}