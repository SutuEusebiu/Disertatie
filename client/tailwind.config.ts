import type { Config } from 'tailwindcss'

// ─────────────────────────────────────────────────────────────────────────────
// DESIGN TOKENS
// All visual design decisions live here. Change values in this file to
// restyle the entire application without touching component code.
// ─────────────────────────────────────────────────────────────────────────────

const colors = {
  // Surfaces (Material dark)
  bg:      '#111827',   // Gray-900 — page / log background
  panel:   '#1F2937',   // Gray-800 — AppBar, TabBar, cards, footer
  overlay: '#374151',   // Gray-700 — input fields, hover states

  // Borders
  border:  '#4B5563',   // Gray-600

  // Text
  text:    '#F9FAFB',   // Gray-50 — primary text
  muted:   '#9CA3AF',   // Gray-400 — secondary/dimmed

  // Brand (Indigo)
  accent:       '#6366F1',   // Indigo-500 — buttons, focus rings, active tabs
  'accent-l':   '#818CF8',   // Indigo-400 — text on dark surfaces
  'accent-dark':'#4338CA',   // Indigo-700 — button hover

  // Semantic
  success: '#34D399',   // Emerald-400
  error:   '#F87171',   // Red-400
  warn:    '#FB923C',   // Orange-400
  purple:  '#A78BFA',   // Violet-400

  // Blueprint node type colors
  'node-event':    '#F87171',
  'node-function': '#6366F1',
  'node-macro':    '#A78BFA',
  'node-variable': '#34D399',
  'node-default':  '#6B7280',
}

const config: Config = {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    // Override default font families
    fontFamily: {
      mono: ['Cascadia Code', 'Fira Code', 'Consolas', 'ui-monospace', 'monospace'],
      sans: ['Inter', 'ui-sans-serif', 'system-ui', 'sans-serif'],
    },
    extend: {
      colors,

      // Border radius scale
      borderRadius: {
        sm:  '4px',
        DEFAULT: '6px',
        lg:  '8px',
        xl:  '12px',
      },

      // Box shadows for elevated elements
      boxShadow: {
        panel: '0 1px 3px rgba(0,0,0,0.5), 0 1px 2px rgba(0,0,0,0.3)',
        modal: '0 11px 15px rgba(0,0,0,0.5), 0 9px 46px rgba(0,0,0,0.3)',
        card:  '0 2px 4px rgba(0,0,0,0.4)',
      },

      // Animation for the status dot pulse
      animation: {
        'pulse-slow': 'pulse 2s cubic-bezier(0.4, 0, 0.6, 1) infinite',
      },
    },
  },
  plugins: [],
}

export default config
