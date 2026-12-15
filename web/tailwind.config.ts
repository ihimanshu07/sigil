import type { Config } from 'tailwindcss';

/**
 * The UI chrome shares the card's palette so the page and the card read as one
 * object. Card-specific colours still come from the theme JSON at runtime —
 * these tokens are for the surrounding interface only.
 */
const config: Config = {
  content: [
    './app/**/*.{ts,tsx}',
    './components/**/*.{ts,tsx}',
    './lib/**/*.{ts,tsx}',
  ],
  theme: {
    extend: {
      colors: {
        ink: {
          DEFAULT: '#1a0f2e',
          deep: '#120a21',
          raised: '#241640',
          high: '#2e1b50',
        },
        neon: {
          pink: '#ff3d8b',
          soft: '#ff7ab0',
          orange: '#ff9a3c',
          sun: '#ffd166',
          purple: '#3a1a5c',
        },
        cream: '#ffe9f3',
        muted: '#c9a7d9',
      },
      fontFamily: {
        display: ['var(--font-display)', 'Oswald', 'Arial Narrow', 'sans-serif'],
        body: ['var(--font-body)', 'Barlow', 'system-ui', 'sans-serif'],
        // Data voice: counts, years, handles and IDs. A monospace with
        // tabular figures keeps columns of numbers in line and reads as
        // instrumentation rather than prose.
        mono: ['ui-monospace', 'SFMono-Regular', 'Menlo', 'Consolas', 'monospace'],
      },
      boxShadow: {
        glow: '0 0 24px -4px rgba(255, 61, 139, 0.55)',
        'glow-sm': '0 0 12px -2px rgba(255, 61, 139, 0.45)',
        'glow-warm': '0 0 28px -6px rgba(255, 154, 60, 0.6)',
        card: '0 24px 60px -24px rgba(0, 0, 0, 0.85)',
      },
      backgroundImage: {
        sunset: 'linear-gradient(180deg, #3a1a5c 0%, #ff3d8b 58%, #ff9a3c 100%)',
        'pink-orange': 'linear-gradient(135deg, #ff3d8b 0%, #ff9a3c 100%)',
      },
      keyframes: {
        'fade-up': {
          '0%': { opacity: '0', transform: 'translateY(8px)' },
          '100%': { opacity: '1', transform: 'translateY(0)' },
        },
        'sweep-in': {
          '0%': { opacity: '0', transform: 'translateX(-12px)' },
          '100%': { opacity: '1', transform: 'translateX(0)' },
        },
        pulse_glow: {
          '0%, 100%': { opacity: '0.55' },
          '50%': { opacity: '1' },
        },
        shimmer: {
          '0%': { backgroundPosition: '-200% 0' },
          '100%': { backgroundPosition: '200% 0' },
        },
      },
      animation: {
        'fade-up': 'fade-up 420ms cubic-bezier(0.22, 1, 0.36, 1) both',
        'sweep-in': 'sweep-in 360ms cubic-bezier(0.22, 1, 0.36, 1) both',
        'pulse-glow': 'pulse_glow 2.4s ease-in-out infinite',
        shimmer: 'shimmer 1.6s linear infinite',
      },
    },
  },
  plugins: [],
};

export default config;
