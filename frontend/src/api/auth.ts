/** 登录态本地存储：token 与用户信息；变更时广播事件让顶栏刷新。 */
import type { AuthSession, AuthUser } from "./types";

const TOKEN_KEY = "stepwise.authToken";
const USER_KEY = "stepwise.authUser";
export const AUTH_CHANGED_EVENT = "stepwise:auth-changed";

export function getAuthToken(): string | null {
  try {
    return localStorage.getItem(TOKEN_KEY);
  } catch {
    return null;
  }
}

export function getAuthUser(): AuthUser | null {
  try {
    const raw = localStorage.getItem(USER_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw);
    if (!parsed || typeof parsed.username !== "string" || typeof parsed.id !== "string") return null;
    return parsed as AuthUser;
  } catch {
    return null;
  }
}

function notifyAuthChanged() {
  try {
    window.dispatchEvent(new Event(AUTH_CHANGED_EVENT));
  } catch {
    /* 非浏览器环境忽略 */
  }
}

export function setAuthSession(session: AuthSession) {
  localStorage.setItem(TOKEN_KEY, session.token);
  localStorage.setItem(USER_KEY, JSON.stringify(session.user));
  notifyAuthChanged();
}

export function updateAuthUser(user: AuthUser) {
  localStorage.setItem(USER_KEY, JSON.stringify(user));
  notifyAuthChanged();
}

export function clearAuthSession() {
  try {
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(USER_KEY);
  } catch {
    /* ignore */
  }
  notifyAuthChanged();
}

export function isLoggedIn(): boolean {
  return Boolean(getAuthToken());
}

export function subscribeAuth(cb: () => void): () => void {
  window.addEventListener(AUTH_CHANGED_EVENT, cb);
  window.addEventListener("storage", cb);
  return () => {
    window.removeEventListener(AUTH_CHANGED_EVENT, cb);
    window.removeEventListener("storage", cb);
  };
}