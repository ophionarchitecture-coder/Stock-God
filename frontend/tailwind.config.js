/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        canvas: "#0B0E14",
        surface: "#121722",
        hairline: "#1E2636",
        up: "#16C784",
        down: "#EA3943",
        slate: "#8B949E",
      },
      fontFamily: {
        mono: ["ui-monospace", "Cascadia Mono", "Consolas", "SF Mono", "Menlo", "monospace"],
      },
    },
  },
  plugins: [],
};
