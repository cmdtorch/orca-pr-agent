// Runs in the head of the page, before the first paint. So it is a script of its own and no module, and it has the
// JavaScript of every browser: nothing transforms it. `vite.config.ts` puts it into the page.
(function () {
  try {
    var theme = localStorage.getItem('theme')
    if (theme === 'light' || theme === 'dark') document.documentElement.dataset.theme = theme
  } catch (error) { /* the browser keeps nothing */ }
})()
