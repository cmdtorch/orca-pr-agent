/** The theme of the page. Without a choice it is the one of the device: `color-scheme` in `styles.css` follows it.
 *  `first-theme.js` sets the saved choice before the first paint. */
export type Theme = 'light' | 'dark'

export function currentTheme(): Theme {
  const chosen = document.documentElement.dataset.theme
  if (chosen === 'light' || chosen === 'dark') return chosen
  return matchMedia('(prefers-color-scheme: light)').matches ? 'light' : 'dark'
}

export function changeTheme(): void {
  const theme = currentTheme() === 'light' ? 'dark' : 'light'
  document.documentElement.dataset.theme = theme
  try {
    localStorage.setItem('theme', theme)
  } catch { /* the browser keeps nothing: the choice holds until the page closes */ }
}
