/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        // Cores semânticas KMZ: valores vêm das variáveis de tema (claro/escuro/cor livre)
        ink: {
          975: 'rgb(var(--kmz-deep-rgb) / <alpha-value>)',
          950: 'rgb(var(--kmz-bg-rgb) / <alpha-value>)',
          900: 'rgb(var(--kmz-surface-rgb) / <alpha-value>)',
          800: 'rgb(var(--kmz-elevated-rgb) / <alpha-value>)',
          700: 'rgb(var(--kmz-hover-rgb) / <alpha-value>)',
        },
        ivory: {
          DEFAULT: 'rgb(var(--kmz-text-rgb) / <alpha-value>)',
          dim: 'rgb(var(--kmz-dim-rgb) / <alpha-value>)',
          faint: 'rgb(var(--kmz-faint-rgb) / <alpha-value>)',
        },
        copper: {
          300: 'rgb(var(--kmz-accent-soft-rgb) / <alpha-value>)',
          400: 'rgb(var(--kmz-accent-soft-rgb) / <alpha-value>)',
          500: 'rgb(var(--kmz-accent-rgb) / <alpha-value>)',
          600: 'rgb(var(--kmz-accent-strong-rgb) / <alpha-value>)',
          950: 'rgb(var(--kmz-accent-strong-rgb) / <alpha-value>)',
        },
      },
      fontFamily: {
        display: ['"Roboto Slab"', 'ui-serif', 'Georgia', 'serif'],
        mono: ['"Roboto Mono"', 'ui-monospace', 'SFMono-Regular', 'monospace'],
      },
    },
  },
  plugins: [],
}