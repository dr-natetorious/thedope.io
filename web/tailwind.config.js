/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        dope: {
          bg: '#0a0a0f',
          surface: '#13131e',
          card: '#16162a',
          border: '#1e1e32',
          text: '#f0f0f5',
          muted: '#7070a0',
          dim: '#404060',
          new: '#f5a623',
          updated: '#e8814a',
          delta: '#f5a623',
        },
      },
      fontFamily: {
        serif: ['Instrument Serif', 'Georgia', 'serif'],
        mono: ['JetBrains Mono', 'ui-monospace', 'monospace'],
      },
    },
  },
  plugins: [],
}
