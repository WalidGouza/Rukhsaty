/** Light, dark or the OS setting. Saved in this browser only; index.html applies it before first paint. */
export type Theme = 'auto' | 'light' | 'dark'

const KEY = 'rukhsaty.theme'

export function getTheme(): Theme {
  const saved = localStorage.getItem(KEY)
  return saved === 'light' || saved === 'dark' ? saved : 'auto'
}

export function setTheme(theme: Theme) {
  const apply = () => {
    const root = document.documentElement
    if (theme === 'auto') {
      localStorage.removeItem(KEY)
      delete root.dataset.theme
    } else {
      localStorage.setItem(KEY, theme)
      root.dataset.theme = theme
    }
  }
  // Cross-fade (README: 200 ms, no flash); browsers without view transitions switch at once
  if (document.startViewTransition) document.startViewTransition(apply)
  else apply()
}
