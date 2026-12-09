/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        unifranz: {
          black: "#111111",
          charcoal: "#1c1c1e",
          orange: "#f37021",
          orangeHover: "#d95a10",
        },
      },
    },
  },
  plugins: [],
};
