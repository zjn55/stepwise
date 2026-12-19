import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { getLearningStats, listProjects, logout } from "../api/client";
import { getLearningHistory, HISTORY_CHANGED, localDay, thisWeek, type LearningRecord } from "../api/history";
import type { AuthUser, LearningStats, Project } from "../api/types";
import { Brand, Icon } from "./Cloud";
import StudyCalendar from "./StudyCalendar";

type Library = {
  user: AuthUser | null;
  projects: Project[];
  history: LearningRecord[];
  loading: boolean;
  error: string;
  retry: () => void;
};
const LibraryContext = createContext<Library | null>(null);
export function useLibrary() {
  const lib = useContext(LibraryContext);
  if (!lib) throw new Error("学习数据需要 Layout");
  return lib;
}

const WEEKDAY = "一二三四五六日";

function Week({ history }: { history: LearningRecord[] }) {
  const [open, setOpen] = useState(false);
  const [stats, setStats] = useState<LearningStats | null>(null);
  const days = new Set(history.flatMap((r) => r.visitDays ?? [localDay(new Date(r.visitedAt))]));
  const week = thisWeek();
  const studiedCount = week.filter((d) => days.has(d)).length;

  useEffect(() => {
    if (!open) return;
    let alive = true;
    getLearningStats()
      .then((res) => {
        if (alive) setStats(res);
      })
      .catch(() => {});
    function onKey(e: KeyboardEvent) {
      if (e.key === "Escape") setOpen(false);
    }
    window.addEventListener("keydown", onKey);
    return () => {
      alive = false;
      window.removeEventListener("keydown", onKey);
    };
  }, [open]);

  return (
    <>
      <div
        className="week week-button"
        title="点击打开学习日历"
        role="button"
        tabIndex={0}
        aria-label="打开学习日历"
        onClick={() => setOpen(true)}
        onKeyDown={(e) => {
          if (e.key === "Enter" || e.key === " ") {
            e.preventDefault();
            setOpen(true);
          }
        }}
      >
        <div className="row">
          <span>本周已学习</span>
          <div>
            <b>{studiedCount}</b> 天
          </div>
        </div>
        <div className="days">
          {week.map((d, i) => (
            <div key={d}>
              <i className={days.has(d) ? "hit" : ""}>{days.has(d) && <Icon name="ok" />}</i>
              {WEEKDAY[i]}
            </div>
          ))}
        </div>
        <span className="week-more">查看日历 →</span>
      </div>
      {open && createPortal(<StudyCalendar history={history} stats={stats} onClose={() => setOpen(false)} />, document.body)}
    </>
  );
}

export default function Layout({ user, children }: { user: AuthUser | null; children: ReactNode }) {
  const { pathname, key } = useLocation();
  const nav = useNavigate();
  const [open, setOpen] = useState(false);
  const [records, setRecords] = useState(getLearningHistory);
  const [catalog, setCatalog] = useState<{ owner: string; projects: Project[]; error: string }>();
  const [revision, setRevision] = useState(0);
  const owner = user?.id ?? "guest";
  const atHome = pathname === "/";
  const section = pathname.startsWith("/courses/") ? "/courses" : pathname;
  const atPaths = pathname === "/paths";
  const onTree = pathname.startsWith("/projects/");
  useEffect(() => {
    const refresh = () => setRecords(getLearningHistory());
    window.addEventListener(HISTORY_CHANGED, refresh);
    window.addEventListener("storage", refresh);
    return () => {
      window.removeEventListener(HISTORY_CHANGED, refresh);
      window.removeEventListener("storage", refresh);
    };
  }, []);
  useEffect(() => {
    let alive = true;
    listProjects()
      .then((projects) => {
        if (alive) setCatalog({ owner, projects, error: "" });
      })
      .catch(() => {
        if (alive) setCatalog({ owner, projects: [], error: "暂时无法加载学习路径。" });
      });
    return () => {
      alive = false;
    };
  }, [owner, revision, section]);
  useEffect(() => {
    setOpen(false);
  }, [key]);
  useEffect(() => {
    function close(e: KeyboardEvent) {
      if (e.key === "Escape") setOpen(false);
    }
    window.addEventListener("keydown", close);
    return () => window.removeEventListener("keydown", close);
  }, []);
  const loading = catalog?.owner !== owner;
  const projects = loading ? [] : catalog.projects;
  // 仅展示当前身份仍有权访问的本机历史，登录合并成功后也会自动归入账号。
  const visible = new Set(projects.map((p) => p.id));
  const history = records.filter((item) => visible.has(item.projectId));
  const error = loading ? "" : catalog.error;
  const retry = () => {
    setCatalog(undefined);
    setRevision((r) => r + 1);
  };
  const loginState = { from: pathname === "/login" ? "/" : pathname };
  const initials = <span className="avatar">{user ? user.username[0].toUpperCase() : "访"}</span>;
  const links = [
    ["/", "home", "学习首页", atHome],
    ["/paths", "map", "我的路径", atPaths || onTree || pathname.startsWith("/courses/")],
    ["/review", "review", "复习巩固", pathname === "/review"],
    ["/history", "clock", "学习记录", pathname === "/history"],
  ] as const;
  return (
    <LibraryContext.Provider value={{ user, projects, history, loading, error, retry }}>
      {open && <button className="scrim" aria-label="收起导航" onClick={() => setOpen(false)} />}
      <aside className={"rail" + (open ? " open" : "")}>
        <img className="sbg" alt="" src="/cloudstep.png" />
        <Brand />
        <nav aria-label="主导航">
          {links.map(([to, name, title, active]) => (
            <Link
              className={"navbtn" + (active ? " on" : "")}
              key={to}
              to={to}
              title={title}
              aria-current={active ? "page" : undefined}
            >
              <Icon name={name} />
              {title}
            </Link>
          ))}
        </nav>
        <div className="rail-quote" aria-hidden="true">
          <span>Keep going higher</span>
          <strong>每一步，都算数。</strong>
        </div>
        <Week history={history} />
        <Link
          to={user ? "/profile" : "/login"}
          state={loginState}
          className="pf"
          title={user ? "个人中心" : "登录 / 注册"}
          data-testid="login-entry"
        >
          {initials}
          <div>
            {user?.username || "登录 / 注册"}
            <small>{user ? "个人中心" : "当前为访客"}</small>
          </div>
          <Icon name="go" />
        </Link>
        {user && (
          <button
            className="signout"
            onClick={async () => {
              await logout().catch(() => {});
              nav("/");
            }}
          >
            退出登录
          </button>
        )}
      </aside>
      <main>
        <header className="mobile row">
          <div className="flow">
            <button aria-label="打开导航" aria-expanded={open} onClick={() => setOpen(true)}>
              <Icon name="menu" />
            </button>
            <Brand />
          </div>
          <Link to={user ? "/profile" : "/login"} state={loginState} aria-label={user ? "个人中心" : "登录 / 注册"}>
            {user ? initials : "登录 / 注册"}
          </Link>
        </header>
        <div className={atHome ? "cloud-home" : "page-main"}>{children}</div>
      </main>
    </LibraryContext.Provider>
  );
}