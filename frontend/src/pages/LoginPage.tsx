import { FormEvent, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { ApiError, login, mergeGuest, register, logout } from "../api/client";
import { getAuthUser, setAuthSession } from "../api/auth";

type Mode = "login" | "register";

function validateUsername(name: string): string {
  if (name.length < 3 || name.length > 24) return "用户名需为 3—24 个字符";
  if (/\s/.test(name) || !/^[\w\u4e00-\u9fff-]+$/.test(name)) {
    return "用户名只能包含中英文、数字、下划线和连字符";
  }
  return "";
}

function validatePassword(password: string): string {
  if (password.length < 6 || password.length > 72) return "密码需为 6—72 个字符";
  if (/\s/.test(password)) return "密码不能包含空白字符";
  return "";
}

function errMessage(e: unknown, fallback: string): string {
  if (e instanceof ApiError) {
    if (e.code === "INVALID_CREDENTIALS") return "用户名或密码错误，请检查后再试。";
    if (e.code === "USERNAME_TAKEN") return "这个用户名已经被注册了，换一个试试。";
    return e.message || fallback;
  }
  if (e instanceof Error) return e.message || fallback;
  return fallback;
}

export default function LoginPage() {
  const nav = useNavigate();
  const location = useLocation();
  const from = (location.state as { from?: string } | null)?.from || "/";

  const [mode, setMode] = useState<Mode>("login");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [notice, setNotice] = useState("");
  const currentUser = getAuthUser();

  function switchMode(next: Mode) {
    setMode(next);
    setErr("");
    setNotice("");
  }

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    if (busy) return;
    const name = username.trim();
    if (!name) {
      setErr("请先填写用户名。");
      return;
    }
    if (!password) {
      setErr("请先填写密码。");
      return;
    }
    if (mode === "register") {
      const nameErr = validateUsername(name);
      if (nameErr) {
        setErr(nameErr);
        return;
      }
      const pwdErr = validatePassword(password);
      if (pwdErr) {
        setErr(pwdErr);
        return;
      }
    }

    setBusy(true);
    setErr("");
    setNotice("");
    try {
      const session = mode === "login" ? await login(name, password) : await register(name, password);
      setAuthSession(session);

      // 登录成功后把当前浏览器里的访客项目合并到账号（必须有 token 之后才能调）
      let mergeMsg = "";
      try {
        const guestId = localStorage.getItem("stepwise.userId");
        if (guestId && guestId !== session.user.id) {
          const merged = await mergeGuest(guestId);
          if (merged.mergedProjects > 0) {
            mergeMsg = `，并把本机 ${merged.mergedProjects} 个旧学习计划合并到了账号`;
          }
        }
      } catch {
        mergeMsg = "；账号已登录，但旧学习数据暂时没有合并成功，可稍后刷新重试";
      }

      setNotice(`${mode === "login" ? "登录" : "注册"}成功，欢迎 ${session.user.username}${mergeMsg}。正在进入云阶…`);
      window.setTimeout(() => nav(from, { replace: true }), 700);
    } catch (e2) {
      setErr(errMessage(e2, mode === "login" ? "登录失败，请稍后重试" : "注册失败，请稍后重试"));
      setBusy(false);
    }
  }

  async function handleLogout() {
    await logout().catch(() => {});
    setBusy(false);
    setNotice("已退出当前账号，回到访客身份。");
    setErr("");
  }

  return (
    <div className="auth-page">
      <div className="auth-deco auth-deco-a" aria-hidden="true" />
      <div className="auth-deco auth-deco-b" aria-hidden="true" />
      <div className="auth-deco auth-deco-c" aria-hidden="true" />

      <div className="auth-card">
        <div className="auth-copy">
          <span className="eyebrow">云阶账号</span>
          <h1>
            {mode === "login" ? "欢迎回来，" : "开始搭你的"}
            <br />
            <span className="accent">{mode === "login" ? "继续往上踏一级。" : "第一级台阶。"}</span>
          </h1>
          <p className="muted">
            {mode === "login"
              ? "登录后可在不同设备找回学习计划和课程进度。最近访问记录保存在当前浏览器。"
              : "只需要一个用户名和密码。现在不登录也可以继续用访客身份学习，之后随时能在这里登录并合并本机数据。"}
          </p>
          <ul className="auth-points">
            <li>访客模式仍然可用，不强制登录</li>
            <li>登录后自动合并当前浏览器里的旧学习计划</li>
            <li>退出登录后回到访客身份，账号数据不会丢</li>
          </ul>
        </div>

        <div className="auth-panel">
          {currentUser && (
            <div className="auth-current">
              <span>
                当前已登录：<strong>{currentUser.username}</strong>
              </span>
              <button type="button" className="btn btn-small btn-ghost" onClick={handleLogout} disabled={busy}>
                退出当前账号
              </button>
            </div>
          )}

          <div className="auth-tabs" role="tablist" aria-label="登录或注册">
            <button
              type="button"
              role="tab"
              aria-selected={mode === "login"}
              className={"auth-tab" + (mode === "login" ? " active" : "")}
              data-testid="auth-tab-login"
              onClick={() => switchMode("login")}
              disabled={busy}
            >
              登录
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={mode === "register"}
              className={"auth-tab" + (mode === "register" ? " active" : "")}
              data-testid="auth-tab-register"
              onClick={() => switchMode("register")}
              disabled={busy}
            >
              注册新账号
            </button>
          </div>

          <form className="auth-form" onSubmit={handleSubmit}>
            <label className="form-field">
              <span className="field-label">用户名</span>
              <span className="field-hint">
                {mode === "register" ? "3—24 个字符，可用中英文、数字、下划线和连字符" : "填写你注册时的用户名"}
              </span>
              <input
                className="input"
                data-testid="auth-username"
                autoComplete="username"
                placeholder="例如：kaixi_learner"
                value={username}
                maxLength={24}
                disabled={busy}
                onChange={(e) => {
                  setUsername(e.target.value);
                  setErr("");
                }}
              />
            </label>

            <label className="form-field">
              <span className="field-label">密码</span>
              <span className="field-hint">
                {mode === "register" ? "6—72 个字符，不要包含空白" : "填写你的登录密码"}
              </span>
              <span className="auth-password-wrap">
                <input
                  className="input"
                  data-testid="auth-password"
                  type={showPassword ? "text" : "password"}
                  autoComplete={mode === "login" ? "current-password" : "new-password"}
                  placeholder="至少 6 个字符"
                  value={password}
                  maxLength={72}
                  disabled={busy}
                  onChange={(e) => {
                    setPassword(e.target.value);
                    setErr("");
                  }}
                />
                <button
                  type="button"
                  className="auth-eye"
                  onClick={() => setShowPassword((v) => !v)}
                  aria-label={showPassword ? "隐藏密码" : "显示密码"}
                  tabIndex={-1}
                >
                  {showPassword ? "隐藏" : "显示"}
                </button>
              </span>
            </label>

            {err && (
              <div className="alert alert-error" role="alert" data-testid="auth-error">
                <span>{err}</span>
              </div>
            )}
            {notice && (
              <div className="alert alert-success" role="status" data-testid="auth-notice">
                <span>{notice}</span>
              </div>
            )}

            <button
              type="submit"
              className="btn btn-primary btn-lg auth-submit"
              data-testid="auth-submit"
              disabled={busy}
            >
              {busy
                ? mode === "login"
                  ? "正在登录…"
                  : "正在注册…"
                : mode === "login"
                  ? "登录并继续学习 →"
                  : "注册并开始学习 →"}
            </button>
          </form>

          <div className="auth-foot">
            <Link to="/" className="back-link">
              ← 先以访客身份看看首页
            </Link>
            <span className="muted small">登录不是必须的，访客也能完整学习。</span>
          </div>
        </div>
      </div>

      <div className="auth-highlights" aria-label="云阶学习体验">
        <div>
          <span aria-hidden="true">🗺️</span>
          <strong>系统化学习路径</strong>
          <small>先学什么、后学什么一目了然</small>
        </div>
        <div>
          <span aria-hidden="true">📈</span>
          <strong>记录你的进步</strong>
          <small>每一步都留下成长足迹</small>
        </div>
        <div>
          <span aria-hidden="true">🏔️</span>
          <strong>达成更高的自己</strong>
          <small>一小步一小步登上山顶</small>
        </div>
      </div>
    </div>
  );
}