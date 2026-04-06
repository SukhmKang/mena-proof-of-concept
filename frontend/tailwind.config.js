/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        terminal: {
          bg: "#0c0c0d",
          surface: "#141416",
          border: "#252528",
          muted: "#3a3a3f",
          text: "#c8c8cc",
          dim: "#6b6b72",
          amber: "#d97706",
          "amber-bright": "#f59e0b",
          "amber-dim": "#92400e",
          green: "#16a34a",
          red: "#dc2626",
          blue: "#2563eb",
        },
      },
      fontFamily: {
        mono: ["'JetBrains Mono'", "Consolas", "monospace"],
        display: ["'Space Grotesk'", "system-ui", "sans-serif"],
      },
    },
  },
  plugins: [],
};
