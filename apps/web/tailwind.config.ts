import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}", "./features/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        graphite: {
          950: "#0a0b0d",
          900: "#111318",
          800: "#1a1d24",
          700: "#262a33",
          600: "#363c48",
        },
        // Six distinct semantic colors (spec section 39's visual
        // language): three branch identities plus three state colors,
        // deliberately non-overlapping so a branch's color is never
        // mistaken for a warning/conflict/verified state.
        cloud: "#3b82f6",
        local: "#14b8a6",
        canonical: "#8b5cf6",
        warning: "#f59e0b",
        conflict: "#ef4444",
        verified: "#22c55e",
      },
    },
  },
  plugins: [],
};

export default config;
