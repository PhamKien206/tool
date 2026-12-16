/** @type {import('tailwindcss').Config} */
export default {
  content: ['./src/popup/**/*.{html,tsx,ts}', './src/options/**/*.{html,tsx,ts}'],
  darkMode: 'class',
  theme: {
    extend: {
      colors: {
        bg: 'var(--qh-bg)',
        card: 'var(--qh-card)',
        line: 'var(--qh-border)',
        fg: 'var(--qh-fg)',
        muted: 'var(--qh-muted)',
        accent: '#7c3aed',
        accent2: '#a855f7',
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', '-apple-system', 'Segoe UI', 'Roboto', 'sans-serif'],
      },
      borderRadius: { xl2: '14px' },
    },
  },
  plugins: [],
};
