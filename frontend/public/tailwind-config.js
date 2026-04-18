/* eslint-disable */
/*
 * Shared Tailwind CDN config - KI-Check
 * ---------------------------------------
 * This file is loaded AFTER the Tailwind CDN script on every page that uses
 * Tailwind utilities (landing, index, roadmap, submission). It mirrors the
 * MD3 token surface declared in styles.css so that Tailwind class names like
 *     bg-primary, text-on-surface, border-outline-variant/20
 * resolve to the same colors the vanilla CSS already uses. This keeps a
 * single source of truth and lets the two systems coexist losslessly.
 *
 * Rule: NEVER add new hues here. Only reshape tokens that already exist in
 * styles.css :root / [data-theme="dark"]. If you need a new color, add it to
 * styles.css first, then alias it here.
 */
window.tailwind = window.tailwind || {};
window.tailwind.config = {
  darkMode: "class",
  theme: {
    extend: {
      colors: {
        primary: "#003747",
        "primary-container": "#084C61",
        "on-primary": "#ffffff",
        "on-primary-container": "#86bbd4",
        "primary-fixed": "#bbe9ff",
        "primary-fixed-dim": "#97cee7",
        "on-primary-fixed": "#001f29",
        "on-primary-fixed-variant": "#054d62",

        secondary: "#875200",
        "secondary-container": "#fea52e",
        "secondary-fixed": "#ffddba",
        "secondary-fixed-dim": "#ffb867",
        "on-secondary": "#ffffff",
        "on-secondary-fixed": "#2b1700",
        "on-secondary-fixed-variant": "#673d00",
        "on-secondary-container": "#6a3f00",

        tertiary: "#6b000f",
        "tertiary-container": "#96001a",
        "tertiary-fixed": "#ffdad8",
        "tertiary-fixed-dim": "#ffb3af",
        "on-tertiary": "#ffffff",
        "on-tertiary-fixed": "#410006",
        "on-tertiary-fixed-variant": "#930019",
        "on-tertiary-container": "#ff9d99",

        background: "#F5F5F0",
        "on-background": "#1A110A",
        surface: "#FFFFFF",
        "surface-bright": "#FFFFFF",
        "surface-dim": "#D4CCC4",
        "surface-variant": "#E5DED6",
        "surface-container-lowest": "#FFFFFF",
        "surface-container-low": "#FAF8F5",
        "surface-container": "#F2EFE9",
        "surface-container-high": "#EAE5DE",
        "surface-container-highest": "#E0D9D0",
        "on-surface": "#1A110A",
        "on-surface-variant": "#6B5A50",
        "inverse-surface": "#2C1F16",
        "inverse-on-surface": "#F5EDE8",
        "inverse-primary": "#94C8DE",
        "surface-tint": "#084C61",

        outline: "#8A7A70",
        "outline-variant": "#C8BEB4",

        error: "#ba1a1a",
        "error-container": "#fde9e9",
        "on-error": "#ffffff",
        "on-error-container": "#93000a",

        // Bridge to existing palette
        "g2g-blue": "#084C61",
        "g2g-yellow": "#C8720A",
      },
      borderRadius: {
        DEFAULT: "0.125rem",
        sm: "0.125rem",
        md: "0.375rem",
        lg: "0.5rem",
        xl: "0.75rem",
        "2xl": "1rem",
        "3xl": "1.5rem",
        full: "9999px",
      },
      fontFamily: {
        headline: ["Manrope", "sans-serif"],
        body: ["Inter", "Manrope", "sans-serif"],
        label: ["Manrope", "sans-serif"],
      },
      boxShadow: {
        // Named shadows mapping to what styles.css already uses
        card: "0 2px 12px rgba(8, 76, 97, 0.08)",
        "card-hover": "0 6px 24px rgba(8, 76, 97, 0.14)",
        ambient: "0 4px 24px rgba(23, 28, 34, 0.03)",
        fab: "0 8px 32px rgba(0, 55, 71, 0.25)",
      },
    },
  },
};
