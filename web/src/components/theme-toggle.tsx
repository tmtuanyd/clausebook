"use client";

import { IconButton } from "./button";
import { ThemeIcon } from "./icons";

/** Runs before the first paint, so a stored choice never flashes the other theme. */
export const THEME_SCRIPT = `try{var t=localStorage.getItem("theme")}catch(e){}document.documentElement.dataset.theme=t||(matchMedia("(prefers-color-scheme: dark)").matches?"dark":"light")`;

export function ThemeToggle() {
  return (
    <IconButton
      label="Switch between light and dark"
      onClick={() => {
        const root = document.documentElement;
        const theme = root.dataset.theme === "dark" ? "light" : "dark";
        root.dataset.theme = theme;
        try {
          localStorage.setItem("theme", theme);
        } catch {
          // Storage can be blocked. The choice then lasts until the page is reloaded.
        }
      }}
    >
      <ThemeIcon />
    </IconButton>
  );
}
