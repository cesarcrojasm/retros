/** @type {import('tailwindcss').Config} */
import forms from '@tailwindcss/forms'

export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      colors: {
        forest: { 50: '#eef6f3', 100: '#d7e9e2', 600: '#1f6257', 700: '#174e47', 800: '#103e38', 900: '#0b302c' },
        sand: { 50: '#faf8f3', 100: '#f1ede3', 200: '#e5dfd1' },
      },
      boxShadow: { soft: '0 12px 38px rgba(26, 54, 48, .08)' },
    },
  },
  plugins: [forms],
}
