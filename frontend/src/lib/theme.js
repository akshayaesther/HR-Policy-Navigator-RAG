/** Theme storage: "dark" (default) or "light", remembered in localStorage and set on <html data-theme>. */
export const THEME_KEY = "navigator-theme";
export const THEMES = ["dark", "light"];

export function getStoredTheme() {
  try {
    const value = window.localStorage.getItem(THEME_KEY);
    return THEMES.includes(value) ? value : "dark";
  } catch {
    return "dark"; // storage blocked: fall back to the default
  }
}

export function applyTheme(theme) {
  document.documentElement.setAttribute("data-theme", theme);
  try {
    window.localStorage.setItem(THEME_KEY, theme);
  } catch {
    /* the choice just will not be remembered */
  }
}
