/**
 * 唯一的数据出入口。页面只 import 这里的函数，不直接 fetch。
 * VITE_USE_MOCK=true 时全部走 mock.ts（断网也能点完整流程）。
 *
 * v1.2：有登录 token 时带 Authorization: Bearer；否则走原有 X-User-Id 访客模式。
 */
import * as mock from "./mock";
import { clearAuthSession, getAuthToken } from "./auth";
import type {
  Achievement,
  Achievements,
  Answer,
  CreateProjectIn,
  FileOut,
  LearningStats,
  PlanTemplate,
  AttemptResult,
  AuthSession,
  AuthUser,
  CompleteResult,
  ComponentCompleteResult,
  Course,
  Lesson,
  MergeGuestResult,
  Project,
  Progress,
  ReviewAnswer,
  ReviewAttemptResult,
  ReviewQuestionsResult,
} from "./types";

const USE_MOCK = import.meta.env.VITE_USE_MOCK === "true";
const BASE = import.meta.env.VITE_API_BASE ?? "";

const USER_KEY = "stepwise.userId";
const LAST_COURSE_KEY = "stepwise.lastCourseId";

export function userId(): string {
  let id = localStorage.getItem(USER_KEY);
  if (!id) {
    // Unlike randomUUID(), getRandomValues() is also available on HTTP.
    const bytes = crypto.getRandomValues(new Uint8Array(16));
    id = Array.from(bytes, (byte) => byte.toString(16).padStart(2, "0")).join("");
    localStorage.setItem(USER_KEY, id);
  }
  return id;
}

export function rememberCourse(courseId: string) {
  localStorage.setItem(LAST_COURSE_KEY, courseId);
}

export function lastCourseId(): string | null {
  return localStorage.getItem(LAST_COURSE_KEY);
}

export class ApiError extends Error {
  code: string;
  status: number;
  details: Record<string, unknown> | null;

  constructor(status: number, code: string, message: string, details: Record<string, unknown> | null) {
    super(message);
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

type CallOptions = {
  /** 是否附带登录/访客身份头；登录、注册接口传 false */
  withAuth?: boolean;
  /** token 失效时是否清登录态并回退访客重试（默认 true）；/auth/me 传 false */
  retryToken?: boolean;
};

async function call<T>(path: string, init?: RequestInit, opts: CallOptions = {}): Promise<T> {
  const { withAuth = true, retryToken = true } = opts;
  const headers: Record<string, string> = {
    ...(init?.body instanceof FormData ? {} : { "Content-Type": "application/json" }),
    ...((init?.headers as Record<string, string> | undefined) ?? {}),
  };
  const token = withAuth ? getAuthToken() : null;
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  } else if (withAuth) {
    headers["X-User-Id"] = userId();
  }

  const resp = await fetch(`${BASE}${path}`, { ...init, headers });
  const text = await resp.text();
  const data = text ? JSON.parse(text) : null;
  if (!resp.ok) {
    const err = data?.error ?? {};
    const code = err.code ?? "UNKNOWN";
    if (resp.status === 401 && code === "AUTH_TOKEN_INVALID" && token && retryToken) {
      clearAuthSession();
      return call<T>(path, init, { withAuth, retryToken: false });
    }
    throw new ApiError(
      resp.status,
      code,
      err.message ?? `请求失败（${resp.status}）`,
      err.details ?? null,
    );
  }
  return data as T;
}

const post = <T,>(path: string, body?: unknown, opts?: CallOptions) =>
  call<T>(path, { method: "POST", body: body === undefined ? undefined : JSON.stringify(body) }, opts);

// ---------- 登录 / 注册（v1.2） ----------

export const register = (username: string, password: string): Promise<AuthSession> =>
  USE_MOCK
    ? mock.mockRegister(username, password)
    : post<AuthSession>("/api/auth/register", { username, password }, { withAuth: false });

export const login = (username: string, password: string): Promise<AuthSession> =>
  USE_MOCK
    ? mock.mockLogin(username, password)
    : post<AuthSession>("/api/auth/login", { username, password }, { withAuth: false });

export async function logout(): Promise<void> {
  try {
    if (USE_MOCK) {
      await mock.mockLogout();
    } else {
      await post<{ ok: boolean }>("/api/auth/logout", undefined, { retryToken: false });
    }
  } catch {
    /* 退出失败也要清掉本地登录态，避免卡住 */
  } finally {
    clearAuthSession();
  }
}

export const getMe = (): Promise<AuthUser> =>
  USE_MOCK ? mock.mockMe() : call<AuthUser>("/api/auth/me", undefined, { retryToken: false });

export const mergeGuest = (guestUserId: string): Promise<MergeGuestResult> =>
  USE_MOCK
    ? mock.mockMergeGuest(guestUserId)
    : post<MergeGuestResult>("/api/auth/merge-guest", { guestUserId });

// ---------- 项目 / 课程 ----------

export const createProject = (input: CreateProjectIn): Promise<Project> =>
  USE_MOCK ? mock.createProject(input) : post<Project>("/api/projects", input);

export const listTemplates = async (): Promise<PlanTemplate[]> =>
  USE_MOCK ? mock.templates : (await call<{ items: PlanTemplate[] }>("/api/plan-templates")).items;

export async function uploadFile(file: File): Promise<FileOut> {
  if (USE_MOCK) throw new Error("离线演示无法解析附件，请连接后端后重试。");
  const body = new FormData();
  body.append("file", file);
  return call<FileOut>("/api/files", { method: "POST", body }, { retryToken: false });
}

export const listProjects = (): Promise<Project[]> => USE_MOCK ? mock.listProjects() : call<Project[]>("/api/projects");

export const getProject = (projectId: string): Promise<Project> =>
  USE_MOCK ? mock.getProject(projectId) : call<Project>(`/api/projects/${projectId}`);

export const deleteProject = (projectId: string): Promise<{ ok: boolean; projectId: string }> =>
  USE_MOCK
    ? mock.deleteProject(projectId)
    : call<{ ok: boolean; projectId: string }>(`/api/projects/${projectId}`, { method: "DELETE" });

export const createCourse = (projectId: string, skillId: string): Promise<Course> => {
  const run = USE_MOCK
    ? mock.createCourse(projectId, skillId)
    : post<Course>(`/api/projects/${projectId}/skills/${skillId}/course`, { regenerate: false });
  return run.then((c) => {
    rememberCourse(c.id);
    return c;
  });
};

export const getCourse = (courseId: string): Promise<Course> =>
  USE_MOCK ? mock.getCourse(courseId) : call<Course>(`/api/courses/${courseId}`);

export const getLesson = (courseId: string, unitId: string): Promise<Lesson> =>
  USE_MOCK ? mock.getLesson(courseId, unitId) : post<Lesson>(`/api/courses/${courseId}/units/${unitId}/lesson`, {});

export const completeComponent = (
  courseId: string,
  unitId: string,
  componentId: string,
): Promise<ComponentCompleteResult> =>
  USE_MOCK
    ? mock.completeComponent(courseId, unitId, componentId)
    : post<ComponentCompleteResult>(`/api/courses/${courseId}/units/${unitId}/components/${componentId}/complete`);

export const submitAttempt = (courseId: string, unitId: string, answers: Answer[]): Promise<AttemptResult> =>
  USE_MOCK
    ? mock.submitAttempt(courseId, unitId, answers)
    : post<AttemptResult>(`/api/courses/${courseId}/units/${unitId}/attempts`, { answers });

export const completeUnit = (courseId: string, unitId: string): Promise<CompleteResult> =>
  USE_MOCK
    ? mock.completeUnit(courseId, unitId)
    : post<CompleteResult>(`/api/courses/${courseId}/units/${unitId}/complete`);

export const getProgress = (courseId: string): Promise<Progress> =>
  USE_MOCK ? mock.getProgress(courseId) : call<Progress>(`/api/courses/${courseId}/progress`);

export const getLearningStats = (): Promise<LearningStats> =>
  USE_MOCK ? mock.mockLearningStats() : call<LearningStats>("/api/me/learning-stats");

export const getAchievements = (): Promise<Achievements> =>
  USE_MOCK ? mock.mockAchievements() : call<Achievements>("/api/achievements");

// ---------- 复习 ----------

export const getReviewQuestions = (projectId: string, count = 5): Promise<ReviewQuestionsResult> =>
  USE_MOCK
    ? mock.getReviewQuestions(projectId, count)
    : call<ReviewQuestionsResult>(
        `/api/review/questions?projectId=${encodeURIComponent(projectId)}&count=${count}`,
      );

export const submitReviewAttempt = (
  projectId: string,
  answers: ReviewAnswer[],
): Promise<ReviewAttemptResult> =>
  USE_MOCK
    ? mock.submitReviewAttempt(projectId, answers)
    : post<ReviewAttemptResult>("/api/review/attempts", { projectId, answers });

export type { Achievement };
