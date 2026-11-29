// FE3-7: the Tailwind build. The deploy workflow runs the standalone CLI
// (no Node needed):
//   tailwindcss -c tailwind.config.js -i static/css/tailwind.input.css -o static/css/site.css --minify
// It keeps only the classes it finds in the files below, so a class built
// from pieces in JavaScript (`bg-${color}-600`) is missed: spell classes out.
module.exports = {
  content: ['./app/templates/**/*.html', './static/js/**/*.js'],
  theme: { extend: {} },
  plugins: [],
};
