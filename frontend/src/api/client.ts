/**
 * 唯一的数据出入口。页面只 import 这里的函数，不直接 fetch。
 * VITE_USE_MOCK=true 时全部走 mock.ts（断网也能点完整流程）。
 */
import * as mock from "./mock";
import type {
  Answer, AttemptResult, CompleteResult, ComponentCompleteResult, Course, Lesson, Project, Progress,
} from "./types";

const USE_MOCK = import.meta.env.VITE_USE_MOCK === "true";
const BASE = import.meta.env.VITE_API_BASE ?? "";

const USER_KEY = "stepwise.userId";
const LAST_COURSE_KEY = "stepwise.lastCourseId";

export function userId(): string {
  let id = localStorage.getItem(USER_KEY);
  if (!id) {
    id = crypto.randomUUID();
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

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  const resp = await fetch(`${BASE}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      "X-User-Id": userId(),
      ...(init?.headers ?? {}),
    },
  });
  const text = await resp.text();
  const data = text ? JSON.parse(text) : null;
  if (!resp.ok) {
    const err = data?.error ?? {};
    throw new ApiError(resp.status, err.code ?? "UNKNOWN", err.message ?? `请求失败（${resp.status}）`, err.details ?? null);
  }
  return data as T;
}

const post = <T,>(path: string, body?: unknown) =>
  call<T>(path, { method: "POST", body: body === undefined ? undefined : JSON.stringify(body) });

export const createProject = (jobTitle: string, jobDescription: string): Promise<Project> =>
  USE_MOCK ? mock.createProject(jobTitle, jobDescription) : post<Project>("/api/projects", { jobTitle, jobDescription });

export const getProject = (projectId: string): Promise<Project> =>
  USE_MOCK ? mock.getProject(projectId) : call<Project>(`/api/projects/${projectId}`);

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
  courseId: string, unitId: string, componentId: string,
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
