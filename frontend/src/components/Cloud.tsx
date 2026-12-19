import { Link } from "react-router-dom";
const paths = {
  eye: "M2 12Q12 -2 22 12Q12 26 2 12ZM15 12a3 3 0 1 1-6 0 3 3 0 0 1 6 0",
  arrow: "M4 12h16m-7-7 7 7-7 7",
  plus: "M12 4v16M4 12h16",
  home: "M3 10l9-7 9 7v11h-6v-7H9v7H3Z",
  peak: "M2 19l8-14 4 7 2-3 6 10H2Zm5-9 3 2 2-3",
  map: "M3 6l6-3 6 3 6-3v15l-6 3-6-3-6 3zM9 3v15M15 6v15",
  book: "M12 6Q8 3 2 5v14q6-2 10 1 4-3 10-1V5q-6-2-10 1v14",
  clock: "M12 7v5l3 2M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0",
  spark: "M10 3Q9 11 2 12q7 1 8 9 1-8 8-9-7-1-8-9ZM19 2v6m-3-3h6",
  flag: "M5 22V3q4-2 8 0t8 0v11q-4 2-8 0t-8 0",
  ok: "M4 12l5 5L20 6",
  lock: "M5 10h14v11H5ZM8 10V6a4 4 0 0 1 8 0v4M12 15v2",
  menu: "M3 6h18M3 12h18M3 18h18",
  go: "M9 5l7 7-7 7",
  sun: "M12 2v3M2 12h3M19 12h3M4 4l3 3M17 7l3-3M6 17a7 7 0 1 1 12 0M2 17h20M6 21h12",
  review: "M4 12a8 8 0 0 1 14-5l2 2M20 12a8 8 0 0 1-14 5l-2-2M18 4v5h-5M6 20v-5h5",
};
export function Icon({ name }: { name: keyof typeof paths }) {
  return (
    <svg
      aria-hidden="true"
      className="ic"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      <path d={paths[name]} />
    </svg>
  );
}
export function Brand() {
  return (
    <Link className="brand" aria-label="云阶首页" to="/">
      <svg viewBox="0 0 54 50">
        <circle cx="42" cy="10" r="8" fill="#ffcb47" />
        <path fill="#fff" d="M14 44a13 13 0 0 1-3-26A16 16 0 0 1 42 22a11 11 0 0 1 0 22z" />
        <path
          d="M10 45h9v-8h8v-8h8v-8h8"
          fill="none"
          stroke="#223a7c"
          strokeWidth="5"
          strokeLinejoin="round"
        />
      </svg>
      <div>
        <strong>云阶</strong>
        <small>Cloudstep</small>
      </div>
    </Link>
  );
}
