import { useState } from "react";

const THEMES = {
  lumina: { name: "Lumina Glass", hint: "Light, with soft color" },
  midnight: { name: "Midnight Studio", hint: "Dark" },
  editorial: { name: "Warm Editorial", hint: "Light, like paper" },
};
type Theme = keyof typeof THEMES;

function savedTheme(): Theme {
  try {
    const t = localStorage.getItem("theme");
    return t && t in THEMES ? (t as Theme) : "lumina";
  } catch {
    return "lumina";
  }
}

export function showTheme(theme: Theme = savedTheme()) {
  document.documentElement.dataset.theme = theme;
}

/** The page's colors. They change right away and are kept in this browser, so they don't wait for Save. */
export function Colors() {
  const [theme, setTheme] = useState<Theme>(savedTheme);
  const choose = (t: Theme) => {
    setTheme(t);
    showTheme(t);
    try {
      localStorage.setItem("theme", t);
    } catch {
      /* private browsing: the choice just isn't kept */
    }
  };
  return (
    <fieldset className="space-y-2">
      <legend className="secondary text-sm mb-2">Changes right away. You don’t need to save.</legend>
      {(Object.keys(THEMES) as Theme[]).map(t => (
        <label key={t} className="flex gap-3 items-center min-h-9 text-sm">
          <input
            type="radio"
            name="theme"
            className="w-4 h-4 shrink-0"
            checked={t === theme}
            onChange={() => choose(t)}
          />
          <span>
            <span className="font-semibold">{THEMES[t].name}</span>
            <span className="muted text-xs ml-2">{THEMES[t].hint}</span>
          </span>
        </label>
      ))}
    </fieldset>
  );
}
