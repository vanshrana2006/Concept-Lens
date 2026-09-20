/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  darkMode: 'class',
  theme: {
    extend: {
      colors: {
        // Depth system
        app:      '#050507',
        surface:  '#0a0b10',
        elevated: '#11121a',
        raised:   '#181924',
        overlay:  '#1d1e2c',
        // Text hierarchy
        primary:   '#f4f4f0',
        secondary: '#a0a0b2',
        tertiary:  '#5a5a70',
        ivory:     '#f4f4f0',
        silver:    '#a0a0b2',
        // Semantic color system
        coral: {
          DEFAULT: '#ff5e36',
          400: '#ff7a57',
          500: '#ff5e36',
          600: '#e04722',
        },
        acid: {
          DEFAULT: '#ccff00',
          400: '#d6ff33',
          500: '#ccff00',
        },
        cyan: {
          DEFAULT: '#00f0ff',
          400: '#33f3ff',
          500: '#00f0ff',
        },
        violet: {
          DEFAULT: '#9d4edd',
          400: '#b366ff',
          500: '#9d4edd',
        },
        // Borders
        hairline: 'rgba(255,255,255,0.06)',
        subtle:   'rgba(255,255,255,0.12)',
        // Brand accent (coral primary)
        brand: {
          50: '#fff2ee', 100: '#ffe2d9', 200: '#ffc8b8',
          300: '#ffa18b', 400: '#ff7a57', 500: '#ff5e36',
          600: '#e04722', 700: '#b83214', 800: '#942b14', 900: '#792816',
        },
        indigo: {
          DEFAULT: '#ff5e36',
          50:  '#fff2ee', 100: '#ffe2d9', 200: '#ffc8b8',
          300: '#ffa18b', 400: '#ff7a57', 500: '#ff5e36',
          600: '#e04722', 700: '#b83214', 800: '#942b14', 900: '#792816', 950: '#421208',
        },
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', 'sans-serif'],
        mono: ['Fira Code', 'ui-monospace', 'monospace'],
      },
      fontSize: {
        '2xs': ['0.625rem', { lineHeight: '1rem' }],
      },
      maxWidth: {
        workspace: '1280px',
      },
      spacing: {
        sidebar: '240px',
      },
      animation: {
        'fade-in':    'fadeIn 0.18s ease-out',
        'slide-up':   'slideUp 0.2s ease-out',
        'slide-in-l': 'slideInLeft 0.2s ease-out',
        'pulse-slow': 'pulse 3s cubic-bezier(0.4, 0, 0.6, 1) infinite',
      },
      keyframes: {
        fadeIn:      { '0%': { opacity: '0' },                               '100%': { opacity: '1' } },
        slideUp:     { '0%': { opacity: '0', transform: 'translateY(6px)' }, '100%': { opacity: '1', transform: 'translateY(0)' } },
        slideInLeft: { '0%': { opacity: '0', transform: 'translateX(-8px)' },'100%': { opacity: '1', transform: 'translateX(0)' } },
      },
      transitionDuration: { DEFAULT: '150ms' },
      backdropBlur: { xs: '2px', glass: '12px', heavy: '20px' },
      borderRadius: {
        card:  '10px',
        panel: '14px',
        btn:   '8px',
        input: '8px',
      },
      boxShadow: {
        'surface': '0 1px 3px 0 rgba(0,0,0,0.4), 0 1px 2px -1px rgba(0,0,0,0.3)',
        'elevated': '0 4px 12px 0 rgba(0,0,0,0.5), 0 2px 4px -1px rgba(0,0,0,0.3)',
        'indigo': '0 0 0 3px rgba(99,102,241,0.25)',
      },
    },
  },
  plugins: [],
}
