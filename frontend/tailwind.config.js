/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{vue,ts}'],
  theme: {
    extend: {
      colors: {
        ink: {
          950: '#eef1ff',
          900: '#f4f6ff',
          850: '#ffffff',
          800: '#eef2ff',
          750: '#e3eafe',
          700: '#dde4fb',
          600: '#c7d2f5',
          500: '#93a5dd',
        },
        brand: {
          50: '#eef2ff',
          100: '#e0e7ff',
          200: '#c7d2fe',
          300: '#a5b4fc',
          400: '#818cf8',
          500: '#6366f1',
          600: '#4f46e5',
          700: '#4338ca',
        },
        accent: {
          400: '#22d3ee',
          500: '#06b6d4',
          600: '#0891b2',
        },
        critical: '#f43f5e',
        high: '#f97316',
        medium: '#eab308',
        low: '#38bdf8',
        info: '#60a5fa',
        healthy: '#10b981',
      },
      fontFamily: {
        sans: ['Inter', 'ui-sans-serif', 'system-ui', 'Segoe UI', 'Roboto', 'Helvetica Neue', 'Arial', 'sans-serif'],
        mono: ['ui-monospace', 'SFMono-Regular', 'Menlo', 'Consolas', 'monospace'],
      },
      boxShadow: {
        panel: '0 1px 2px 0 rgba(67,56,202,0.05), 0 12px 32px -16px rgba(79,70,229,0.28)',
        glow: '0 10px 36px -8px rgba(99,102,241,0.55)',
        lift: '0 18px 44px -12px rgba(79,70,229,0.38)',
      },
      backgroundImage: {
        'grid-fade': 'radial-gradient(circle at 16% 0%, rgba(99,102,241,0.16), transparent 46%), radial-gradient(circle at 86% 8%, rgba(34,211,238,0.14), transparent 42%), radial-gradient(circle at 55% 110%, rgba(249,115,22,0.08), transparent 45%)',
        'brand-gradient': 'linear-gradient(135deg, #4f46e5 0%, #6366f1 38%, #06b6d4 100%)',
        'brand-text': 'linear-gradient(120deg, #4338ca, #6366f1 45%, #0891b2)',
      },
      keyframes: {
        'rise-in': {
          '0%': { opacity: '0', transform: 'translateY(14px)' },
          '100%': { opacity: '1', transform: 'translateY(0)' },
        },
        'fade-in': {
          '0%': { opacity: '0' },
          '100%': { opacity: '1' },
        },
        'slide-in-right': {
          '0%': { opacity: '0', transform: 'translateX(24px)' },
          '100%': { opacity: '1', transform: 'translateX(0)' },
        },
        'pop-in': {
          '0%': { opacity: '0', transform: 'scale(0.96) translateY(4px)' },
          '100%': { opacity: '1', transform: 'scale(1) translateY(0)' },
        },
        'float-slow': {
          '0%, 100%': { transform: 'translateY(0)' },
          '50%': { transform: 'translateY(-8px)' },
        },
        'pulse-ring': {
          '0%': { boxShadow: '0 0 0 0 rgba(244,63,94,0.55)' },
          '100%': { boxShadow: '0 0 0 10px rgba(244,63,94,0)' },
        },
        'shimmer': {
          '0%': { backgroundPosition: '-400px 0' },
          '100%': { backgroundPosition: '400px 0' },
        },
      },
      animation: {
        'rise-in': 'rise-in 0.55s cubic-bezier(0.22, 1, 0.36, 1) both',
        'fade-in': 'fade-in 0.4s ease both',
        'slide-in-right': 'slide-in-right 0.45s cubic-bezier(0.22, 1, 0.36, 1) both',
        'pop-in': 'pop-in 0.35s cubic-bezier(0.34, 1.56, 0.64, 1) both',
        'float-slow': 'float-slow 6s ease-in-out infinite',
        'pulse-ring': 'pulse-ring 1.6s cubic-bezier(0.22, 1, 0.36, 1) infinite',
      },
    },
  },
  plugins: [],
}
