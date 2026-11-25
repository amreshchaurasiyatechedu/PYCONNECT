/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        ink: "#17243A",
        muted: "#68758B",
        canvas: "#F8FAFF",
        brand: "#8DB9F0",
        "brand-dark": "#17243A",
        line: "#DCE4F0",
        warm: "#F5B69E",
        lavender: "#E9E8F8",
      },
      boxShadow: {
        soft: "0 18px 55px rgba(42, 70, 120, .12)",
      },
      fontFamily: {
        sans: ["Inter", "ui-sans-serif", "system-ui", "sans-serif"],
      },
    },
  },
  plugins: [],
};
