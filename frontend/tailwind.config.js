/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        paper: "#f7f3ea",
        ink: "#1f1c18",
        seal: "#a8342a",
        step: "#2f5d50",
        line: "#ddd4c4",
      },
      fontFamily: {
        serif: ['"Songti SC"', '"Source Han Serif SC"', "serif"],
      },
    },
  },
  plugins: [],
};
