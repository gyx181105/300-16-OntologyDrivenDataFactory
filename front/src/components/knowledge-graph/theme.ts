/** 轻量主题订阅：监听 `html[data-theme]` / `class` / 系统偏好。 */

export type ResolvedTheme = "light" | "dark";

export function resolvedTheme(): ResolvedTheme {
  if (typeof document === "undefined") return "dark";
  const root = document.documentElement;
  const explicit = root.dataset.theme;
  if (explicit === "light" || explicit === "dark") return explicit;
  if (root.classList.contains("dark")) return "dark";
  if (root.classList.contains("light")) return "light";
  return window.matchMedia("(prefers-color-scheme: dark)").matches
    ? "dark"
    : "light";
}

export function onThemeChange(fn: (t: ResolvedTheme) => void): () => void {
  if (typeof document === "undefined") return () => {};
  const emit = () => fn(resolvedTheme());
  const mo = new MutationObserver(emit);
  mo.observe(document.documentElement, {
    attributes: true,
    attributeFilter: ["data-theme", "class"],
  });
  const mq = window.matchMedia("(prefers-color-scheme: dark)");
  mq.addEventListener("change", emit);
  return () => {
    mo.disconnect();
    mq.removeEventListener("change", emit);
  };
}
