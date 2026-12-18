/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        paper: "#f5f2e9",
        ink: "#202820",
        seal: "#a8342a",
        step: "#2b5142",
        line: "#d9d4c6",
      },
      fontFamily: {
        serif: ["var(--serif)"],
      },
    },
  },
  plugins: [],
};
