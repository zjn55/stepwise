import { useState, type ReactNode } from "react";
import { Link, useNavigate } from "react-router-dom";
import type { Course, UnitItem } from "../api/types";
import Hiker, { stageIndex } from "./Hiker";
import { Icon } from "./Cloud";

// 路径坐标为插画宽高的百分比。2–5 个单元按数量选取沿途的转弯处。
const stops = [
  [57, 87],
  [63, 75],
  [79, 62],
  [82, 42.5],
  [78.5, 31],
];
const labels = { done: "已完成", now: "当前单元", lock: "待解锁" };
export default function Mountain({ course, children }: { course: Course | null; children: ReactNode }) {
  const [hidden, setHidden] = useState(false);
  const [notice, setNotice] = useState("");
  const nav = useNavigate();
  const units = course?.units ?? [];
  const current =
    course?.progress.completedUnits === units.length
      ? undefined
      : units.find((u) => u.unitId === course?.progress.currentUnitId);
  const finished = !!course && course.progress.completedUnits === units.length;
  const state = (u: UnitItem) => (u.status === "completed" ? "done" : current === u ? "now" : "lock");
  function enter(u: UnitItem) {
    if (!course) return;
    if (state(u) === "lock") {
      setNotice("请先完成第 " + current?.order + " 级，再解锁后续单元。");
      return;
    }
    nav("/courses/" + course.id + "/units/" + u.unitId);
  }
  return (
    <>
      <section className="hero">
        <div className={"scene" + (hidden ? " hidden" : "")}>
          <img className="paint" src="/cloudstep.png" alt="通向云海山顶的石阶" />
          <Hiker key={course?.id + ":" + course?.progress.completedUnits} course={course} />
          {units.map((u, j) => {
            const index = stageIndex(j, units.length);
            const [x, y] = stops[index];
            return (
              <button
                key={u.unitId}
                title={u.title}
                aria-label={labels[state(u)] + " · " + u.title}
                onClick={() => enter(u)}
                className={"point " + state(u) + " p" + index + (index === 4 ? " last" : "")}
                style={{ left: x + "%", top: y + "%" }}
              >
                {state(u) === "done" ? <Icon name="ok" /> : String(u.order).padStart(2, "0")}
                {current === u ? (
                  <span>{u.title}</span>
                ) : finished && index === 4 ? (
                  <span>已登顶</span>
                ) : null}
              </button>
            );
          })}
        </div>
        {units.length > 0 && (
          <button className="toggle flow" aria-pressed={hidden} onClick={() => setHidden(!hidden)}>
            <Icon name={hidden ? "map" : "eye"} />
            {hidden ? "显示路线" : "隐藏路线"}
          </button>
        )}
        {children}
      </section>
      {notice && (
        <button role="status" className="lock-tip" onClick={() => setNotice("")}>
          {notice}　×
        </button>
      )}
      {course && units.length > 0 && (
        <section className="content">
          <div className="row heading">
            <h2>{finished ? "已登顶" : "继续学习"}</h2>
            <Link className="flow" to={"/courses/" + course.id}>
              课程目录 <Icon name="go" />
            </Link>
          </div>
          <div className="current">
            <Link className="tile" aria-label="返回技能树" to={"/projects/" + course.projectId}>
              <Icon name="peak" />
            </Link>
            <div className="details">
              <h3>{course.skillName}</h3>
              <p>{current ? "第 " + current.order + " 级 · " + current.title : "全部单元已完成"}</p>
            </div>
            <div className="percent">
              <div className="row">
                完成 {course.progress.completedUnits} / {units.length} 级 <b>{course.progress.percent}%</b>
              </div>
              <div className="resume-bar">
                <div style={{ width: course.progress.percent + "%" }} />
              </div>
            </div>
            <button
              className="primary"
              data-testid="continue-last"
              onClick={() => enter(current ?? units[0])}
            >
              {finished ? "回顾课程" : "进入课程"} <Icon name="arrow" />
            </button>
          </div>
          <div className="trackline">
            {units.map((u) => (
              <button key={u.unitId} className={"stage " + state(u)} title={u.title} onClick={() => enter(u)}>
                <i>{state(u) === "done" && <Icon name="ok" />}</i>
                <small>
                  {String(u.order).padStart(2, "0")}　{labels[state(u)]}
                </small>
                {u.title}
              </button>
            ))}
          </div>
        </section>
      )}
    </>
  );
}
