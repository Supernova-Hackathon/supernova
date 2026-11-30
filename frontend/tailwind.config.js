/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      fontFamily: {
        // Latin from the system font; Gujarati and Devanagari glyphs fall through to the bundled Noto fonts.
        sans: ['system-ui', '"Noto Sans Gujarati"', '"Noto Sans Devanagari"', 'sans-serif'],
      },
      colors: {
        // The shop palette: teal for actions, saffron for warmth and attention.
        brand: {
          50: '#effaf8',
          100: '#d6f1ec',
          200: '#ade2d9',
          300: '#7bcdc0',
          400: '#4bb1a3',
          500: '#2c9587',
          600: '#1f786e',
          700: '#1b6159',
          800: '#194e49',
          900: '#17413d',
          950: '#082624',
        },
        saffron: {
          50: '#fff8ec',
          100: '#ffefd2',
          200: '#ffdba4',
          300: '#ffc16b',
          400: '#ff9c30',
          500: '#fe7f0a',
          600: '#ef6300',
          700: '#c64902',
          800: '#9d390b',
          900: '#7e310c',
        },
      },
      boxShadow: {
        card: '0 1px 2px rgb(28 25 23 / 0.04), 0 4px 16px -4px rgb(28 25 23 / 0.08)',
        lift: '0 10px 30px -8px rgb(27 97 89 / 0.45)',
      },
      keyframes: {
        ripple: {
          '0%': { transform: 'scale(1)', opacity: '0.45' },
          '100%': { transform: 'scale(1.75)', opacity: '0' },
        },
        breathe: {
          '0%, 100%': { transform: 'scale(1)' },
          '50%': { transform: 'scale(1.04)' },
        },
        'slide-up': {
          '0%': { transform: 'translateY(100%)' },
          '100%': { transform: 'translateY(0)' },
        },
        'fade-in': {
          '0%': { opacity: '0' },
          '100%': { opacity: '1' },
        },
        'pop-in': {
          '0%': { transform: 'translateY(8px)', opacity: '0' },
          '100%': { transform: 'translateY(0)', opacity: '1' },
        },
      },
      animation: {
        ripple: 'ripple 1.8s cubic-bezier(0, 0, 0.2, 1) infinite',
        breathe: 'breathe 3s ease-in-out infinite',
        'slide-up': 'slide-up 220ms cubic-bezier(0.2, 0.8, 0.2, 1)',
        'fade-in': 'fade-in 180ms ease-out',
        'pop-in': 'pop-in 220ms ease-out',
      },
    },
  },
  plugins: [],
}
