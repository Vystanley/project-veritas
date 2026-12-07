/** @type {import('tailwindcss').Config} */

// Colours are CSS variables (RGB triplets, see src/index.css) so the same
// class names work in light and dark mode and still support `/opacity`.
const token = (name) => `rgb(var(--${name}) / <alpha-value>)`;

export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        paper: token("paper"),
        sheet: token("sheet"),
        ink: token("ink"),
        "ink-2": token("ink-2"),
        "ink-3": token("ink-3"),
        rule: token("rule"),
        accent: token("accent"),
        "v-true": token("v-true"),
        "v-mostly-true": token("v-mostly-true"),
        "v-mixed": token("v-mixed"),
        "v-mostly-false": token("v-mostly-false"),
        "v-false": token("v-false"),
        "v-unknown": token("v-unknown"),
      },
      fontFamily: {
        serif: ['"Newsreader"', "ui-serif", "Georgia", "serif"],
        sans: ['"IBM Plex Sans"', "ui-sans-serif", "system-ui", "sans-serif"],
        mono: ['"IBM Plex Mono"', "ui-monospace", "SFMono-Regular", "monospace"],
      },
      maxWidth: {
        page: "72rem",
        prose: "38rem",
      },
      keyframes: {
        "fade-up": {
          from: { opacity: "0", transform: "translateY(6px)" },
          to: { opacity: "1", transform: "none" },
        },
      },
      animation: {
        "fade-up": "fade-up 400ms cubic-bezier(.2,.7,.2,1) both",
      },
    },
  },
  plugins: [],
};
