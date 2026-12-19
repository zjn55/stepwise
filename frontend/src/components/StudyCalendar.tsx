import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { localDay, type LearningRecord } from "../api/history";
import type { LearningStats } from "../api/types";

const WEEKDAYS = ["一", "二", "三", "四", "五", "六", "日"];

function pad(n: number) {
  return String(n).padStart(2, "0");
}
function keyOf(date: Date) {
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
}
function parseKey(key: string) {
  const [y, m, d] = key.split("-").map(Number);
  return new Date(y, m - 1, d);
}
function recordDays(record: LearningRecord): string[] {
  return record.visitDays?.length ? record.visitDays : [localDay(new Date(record.visitedAt))];
}

export default function StudyCalendar({
  history,
  stats,
  onClose,
}: {
  history: LearningRecord[];
  stats: LearningStats | null;
  onClose: () => void;
}) {
  const today = new Date();
  const todayKey = keyOf(today);
  const [todayY] = useState(today.getFullYear());
  const [view, setView] = useState<"month" | "year">("month");
  const [cursor, setCursor] = useState({ year: today.getFullYear(), month: today.getMonth() });
  const [selectedDay, setSelectedDay] = useState(todayKey);

  const byDay = useMemo(() => {
    const map = new Map<string, LearningRecord[]>();
    for (const record of history) {
      for (const day of recordDays(record)) {
        const list = map.get(day) ?? [];
        if (!list.some((x) => x.courseId === record.courseId)) list.push(record);
        map.set(day, list);
      }
    }
    return map;
  }, [history]);

  const studiedDays = useMemo(() => new Set(byDay.keys()), [byDay]);
  const monthPrefix = `${cursor.year}-${pad(cursor.month + 1)}`;
  const yearPrefix = `${cursor.year}-`;
  const monthDays = [...studiedDays].filter((d) => d.startsWith(monthPrefix));
  const yearDays = [...studiedDays].filter((d) => d.startsWith(yearPrefix));

  const selectedRecords = selectedDay ? byDay.get(selectedDay) ?? [] : [];
  const selectedDate = selectedDay ? parseKey(selectedDay) : null;

  const firstDay = new Date(cursor.year, cursor.month, 1);
  const offset = (firstDay.getDay() + 6) % 7;
  const daysInMonth = new Date(cursor.year, cursor.month + 1, 0).getDate();
  const trailing = (7 - ((offset + daysInMonth) % 7)) % 7;

  function moveMonth(delta: number) {
    setCursor((c) => {
      let m = c.month + delta;
      let y = c.year;
      if (m < 0) {
        m = 11;
        y -= 1;
      } else if (m > 11) {
        m = 0;
        y += 1;
      }
      return { year: y, month: m };
    });
  }

  function openMonth(year: number, month: number) {
    setCursor({ year, month });
    setView("month");
    setSelectedDay("");
  }

  function goToday() {
    setCursor({ year: todayY, month: today.getMonth() });
    setSelectedDay(todayKey);
    setView("month");
  }

  function renderMonthCell(day: number, muted = false) {
    const date = new Date(cursor.year, cursor.month, day);
    // 用本地年月日拼 key，避免日期跨月时的时区误差
    const key = `${cursor.year}-${pad(cursor.month + 1)}-${pad(day)}`;
    const count = byDay.get(key)?.length ?? 0;
    const classes = [
      "cal-day",
      count ? "studied" : "",
      key === todayKey ? "today" : "",
      key === selectedDay ? "selected" : "",
      muted ? "muted" : "",
    ]
      .filter(Boolean)
      .join(" ");
    return (
      <button
        type="button"
        className={classes}
        key={key}
        onClick={() => setSelectedDay(key)}
        aria-label={`${cursor.year}年${cursor.month + 1}月${day}日${count ? `，学习 ${count} 门课程` : ""}`}
      >
        <span>{date.getDate()}</span>
        {count > 0 && <i className="cal-dot">{count > 1 ? count : ""}</i>}
      </button>
    );
  }

  const monthTitle = `${cursor.year}年${cursor.month + 1}月`;
  const selectedWeek = selectedDate ? WEEKDAYS[(selectedDate.getDay() + 6) % 7] : "";

  return (
    <div className="week-modal-backdrop" role="presentation" onClick={onClose}>
      <div
        className="week-modal study-calendar"
        role="dialog"
        aria-modal="true"
        aria-label="学习日历"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="week-modal-head">
          <div>
            <span className="eyebrow">学习足迹</span>
            <h2>学习日历</h2>
            <p className="muted small">按天回看你的全部学习记录，切换月份或年份查看。</p>
          </div>
          <div className="calendar-head-actions">
            <div className="calendar-view-toggle" role="tablist" aria-label="日历视图">
              <button
                type="button"
                role="tab"
                aria-selected={view === "month"}
                className={view === "month" ? "active" : ""}
                onClick={() => setView("month")}
              >
                月视图
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={view === "year"}
                className={view === "year" ? "active" : ""}
                onClick={() => setView("year")}
              >
                年视图
              </button>
            </div>
            <button type="button" className="week-modal-close" aria-label="关闭" onClick={onClose}>
              ×
            </button>
          </div>
        </div>

        <div className="week-modal-summary calendar-summary">
          <div>
            <b>{monthDays.length}</b>
            <span>本月学习天数</span>
          </div>
          <div>
            <b>{yearDays.length}</b>
            <span>{cursor.year} 年学习天数</span>
          </div>
          <div>
            <b>{studiedDays.size}</b>
            <span>累计有记录天数</span>
          </div>
          <div>
            <b>{stats ? stats.currentStreakDays : "--"}</b>
            <span>当前连续天数</span>
          </div>
        </div>

        {view === "month" ? (
          <>
            <div className="calendar-toolbar">
              <div className="calendar-nav">
                <button type="button" aria-label="上个月" onClick={() => moveMonth(-1)}>
                  ←
                </button>
                <strong>{monthTitle}</strong>
                <button type="button" aria-label="下个月" onClick={() => moveMonth(1)}>
                  →
                </button>
              </div>
              <div className="calendar-toolbar-right">
                <span className="calendar-legend">
                  <i className="legend-dot" /> 有学习记录
                </span>
                <button type="button" className="calendar-today-btn" onClick={goToday}>
                  回到今天
                </button>
              </div>
            </div>

            <div className="calendar-month-grid">
              {WEEKDAYS.map((w) => (
                <span className="cal-weekday" key={w}>
                  周{w}
                </span>
              ))}
              {Array.from({ length: offset }, (_, i) => (
                <span className="cal-blank" key={`blank-${i}`} />
              ))}
              {Array.from({ length: daysInMonth }, (_, i) => renderMonthCell(i + 1))}
              {Array.from({ length: trailing }, (_, i) => (
                <span className="cal-blank" key={`tail-${i}`} />
              ))}
            </div>

            <div className="calendar-day-detail">
              <div className="calendar-day-head">
                <div>
                  <strong>
                    {selectedDate
                      ? `${selectedDate.getFullYear()}年${selectedDate.getMonth() + 1}月${selectedDate.getDate()}日`
                      : "选择一天查看记录"}
                  </strong>
                  {selectedDate && <span className="muted small">周{selectedWeek}</span>}
                </div>
                {selectedDay === todayKey && <span className="calendar-today-tag">今天</span>}
              </div>
              {selectedRecords.length ? (
                <div className="calendar-day-list">
                  {selectedRecords.map((item) => (
                    <Link
                      key={item.courseId}
                      to={`/courses/${item.courseId}`}
                      className="week-day-course"
                      onClick={onClose}
                    >
                      <strong>{item.skillName}</strong>
                      <small>{item.jobTitle || "学习计划"}</small>
                    </Link>
                  ))}
                </div>
              ) : (
                <p className="calendar-day-empty">这一天没有学习记录，点日历上有颜色的日期可以查看当天学过的课程。</p>
              )}
            </div>
          </>
        ) : (
          <>
            <div className="calendar-toolbar">
              <div className="calendar-nav">
                <button type="button" aria-label="上一年" onClick={() => setCursor((c) => ({ ...c, year: c.year - 1 }))}>
                  ←
                </button>
                <strong>{cursor.year}年</strong>
                <button type="button" aria-label="下一年" onClick={() => setCursor((c) => ({ ...c, year: c.year + 1 }))}>
                  →
                </button>
              </div>
              <div className="calendar-toolbar-right">
                <span className="calendar-legend">
                  <i className="legend-dot" /> 有学习记录
                </span>
                <button type="button" className="calendar-today-btn" onClick={goToday}>
                  回到今天
                </button>
              </div>
            </div>

            <div className="calendar-year-grid">
              {Array.from({ length: 12 }, (_, m) => {
                const monthKey = `${cursor.year}-${pad(m + 1)}`;
                const studiedCount = [...studiedDays].filter((d) => d.startsWith(monthKey)).length;
                const first = new Date(cursor.year, m, 1);
                const blank = (first.getDay() + 6) % 7;
                const total = new Date(cursor.year, m + 1, 0).getDate();
                return (
                  <button
                    type="button"
                    className={"year-month" + (studiedCount ? " has-study" : "")}
                    key={m}
                    onClick={() => openMonth(cursor.year, m)}
                  >
                    <span className="year-month-head">
                      <b>{m + 1}月</b>
                      <small>{studiedCount ? `${studiedCount} 天` : "—"}</small>
                    </span>
                    <span className="year-month-grid">
                      {Array.from({ length: blank }, (_, i) => (
                        <i key={`b-${i}`} className="ym-blank" />
                      ))}
                      {Array.from({ length: total }, (_, i) => {
                        const key = `${cursor.year}-${pad(m + 1)}-${pad(i + 1)}`;
                        return (
                          <i
                            key={key}
                            className={
                              "ym-day" +
                              (studiedDays.has(key) ? " on" : "") +
                              (key === todayKey ? " today" : "")
                            }
                          >
                            {i + 1}
                          </i>
                        );
                      })}
                    </span>
                  </button>
                );
              })}
            </div>
            <p className="calendar-year-tip muted small">点击任意月份，可切换到该月的日历视图查看每天学习的课程。</p>
          </>
        )}

        <div className="week-modal-foot">
          <span className="muted small">记录来自当前浏览器最近访问过的课程</span>
          <Link to="/history" className="btn btn-primary" onClick={onClose}>
            查看完整学习记录 →
          </Link>
        </div>
      </div>
    </div>
  );
}