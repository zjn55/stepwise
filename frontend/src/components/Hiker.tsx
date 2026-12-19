import { useLayoutEffect, useRef } from "react";
import type { Course } from "../api/types";

// 脚底在插画上的百分比坐标，转弯处加密采样。第三列是相对于近景的比例。
const trail = [
  [58, 82, 1],
  [60, 78, 0.97],
  [63, 74, 0.94],
  [68, 70, 0.91],
  [74, 66, 0.86],
  [78, 62, 0.82],
  [79.4, 59, 0.79],
  [78, 56, 0.76],
  [74.6, 52, 0.73],
  [74.2, 50, 0.72],
  [76, 47, 0.7],
  [80, 43, 0.67],
  [84.6, 39, 0.64],
  [85, 37, 0.62],
  [83, 35, 0.6],
  [79, 32.6, 0.58],
  [78.4, 31, 0.56],
  [79.5, 29.5, 0.55],
  [83.5, 27, 0.53],
  [84.2, 25.6, 0.52],
  [81.6, 23, 0.5],
  [82, 22, 0.49],
  [83.4, 19.6, 0.48],
];
const stages = [0, 3, 7, 13, 18];
export function stageIndex(order: number, count: number) {
  return Math.round((order * (stages.length - 1)) / Math.max(1, count - 1));
}

function position(i: number) {
  const [x, y, scale] = trail[i];
  return { left: x + "%", top: y + "%", transform: `translate(-50%, -100%) scale(${scale})` };
}

// 只记住动画起点，实际位置始终取自服务端课程进度。
function key(course: Course) {
  return "cloudstep.trail." + course.id;
}
export function rememberStart(course: Course) {
  try {
    if (sessionStorage.getItem(key(course)) === null)
      sessionStorage.setItem(key(course), String(course.progress.completedUnits));
  } catch {
    /* 浏览器禁用存储时直接显示当前位置 */
  }
}

export default function Hiker({ course }: { course: Course | null }) {
  const ref = useRef<HTMLDivElement>(null);
  const origin = useRef<number | null>(null);
  const count = course?.units.length ?? 0;
  const done = course?.progress.completedUnits ?? 0;
  const summit = count > 0 && done >= count;
  const end = summit ? trail.length - 1 : (stages[stageIndex(done, count)] ?? 0);
  useLayoutEffect(() => {
    const el = ref.current;
    if (!course || !count || !el) return;
    let before = done;
    try {
      before = origin.current ?? Number(sessionStorage.getItem(key(course)) ?? done);
      origin.current = before;
      sessionStorage.setItem(key(course), String(done));
    } catch {
      return;
    }
    if (
      !Number.isInteger(before) ||
      before < 0 ||
      before >= done ||
      matchMedia("(prefers-reduced-motion: reduce)").matches
    )
      return;
    const start = stages[stageIndex(before, count)];
    const frames = trail.slice(start, end + 1).map((_, i) => position(start + i));
    const walk = el.animate(frames, {
      duration: Math.min(3800, 750 + frames.length * 135),
      easing: "ease-in-out",
    });
    el.classList.add("walking");
    walk.onfinish = () => {
      el.classList.remove("walking");
      if (summit) el.classList.add("celebrate");
    };
    return () => {
      walk.cancel();
      el.classList.remove("walking", "celebrate");
    };
  }, [course, count, done, end, summit]);
  return (
    <div
      ref={ref}
      className="hiker"
      style={position(end)}
      data-stage={summit ? "summit" : done + 1}
      role="img"
      aria-label={summit ? "登山者已登顶" : count ? "登山者在第 " + (done + 1) + " 级" : "登山者在山脚"}
    >
      <svg viewBox="0 0 46 110" aria-hidden="true">
        <defs>
          <linearGradient id="coat">
            <stop stopColor="#fff58a" />
            <stop offset=".32" stopColor="#ffbd09" />
            <stop offset="1" stopColor="#b65108" />
          </linearGradient>
          <linearGradient id="pack" x2=".85" y2="1">
            <stop stopColor="#469edd" />
            <stop offset=".55" stopColor="#124c94" />
            <stop offset="1" stopColor="#102452" />
          </linearGradient>
        </defs>
        <g fill="#584c41" stroke="#40332a" strokeWidth="1.4">
          <g className="stride">
            <path d="M11 54L23 56 21 80 19 103 12 103 13 81Z" />
            <path fill="#242637" d="M12 100L19 101 19 108 9 108Z" />
            <path stroke="#b09869" d="M13 60L15 79 14 97" />
          </g>
          <g className="stride other">
            <path d="M22 56L34 55 31 82 30 101 24 102 23 81Z" />
            <path fill="#242637" d="M24 99L31 98 34 105 24 106Z" />
          </g>
        </g>
        <path fill="#182d46" d="M15 14Q12 1 23 1Q34 1 31 15L28 21H18Z" />
        <path
          fill="url(#coat)"
          stroke="#99511c"
          d="M15 18L12 13Q23 9 34 14L31 19Q43 22 44 56L39 60 35 41 36 63Q24 67 10 63L11 40 6 60 2 56Q3 24 15 18Z"
        />
        <path fill="#45382d" d="M2 56L7 57 6 65 2 63ZM39 57L44 55 44 63 41 65Z" />
        <path
          fill="url(#pack)"
          stroke="#102f5c"
          strokeWidth="1.6"
          d="M10 29Q10 19 23 19Q36 19 36 29L38 54Q36 59 23 59Q10 59 8 54Z"
        />
        <path fill="none" stroke="#73b3d7" strokeWidth="1.6" d="M12 32Q23 36 34 32M13 53V43Q23 39 33 43V53" />
        <path fill="#ffc73b" d="M21 34H25V38H21Z" />
      </svg>
      {summit && <i />}
    </div>
  );
}
