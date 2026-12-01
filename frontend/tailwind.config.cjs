/** @type {import('tailwindcss').Config} */
module.exports = {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    screens: {
      sm: "480px",
      md: "768px",
      lg: "1024px",
      xl: "1280px",
      "2xl": "1536px",
    },
    extend: {
      colors: {
        canvas: "var(--yl-surface-canvas)",
        ink: "var(--yl-text-primary)",
        muted: "var(--yl-text-secondary)",
        brand: "var(--yl-action-primary)",
      },
      fontFamily: {
        serif: "var(--yl-font-serif)",
        sans: "var(--yl-font-sans)",
      },
    },
  },
  plugins: [],
};
