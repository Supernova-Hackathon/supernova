/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      fontFamily: {
        // Latin from the system font; Gujarati and Devanagari glyphs fall through to the bundled Noto fonts.
        sans: ['system-ui', '"Noto Sans Gujarati"', '"Noto Sans Devanagari"', 'sans-serif'],
      },
    },
  },
  plugins: [],
}
