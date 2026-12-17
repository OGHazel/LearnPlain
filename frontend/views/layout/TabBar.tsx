// Untere Tab-Leiste wie im Prototyp. Während Sitzung und Einstufung ausgeblendet.
const TABS = [
  { href: "/", e: "🏠", n: "Heute" }, { href: "/weg", e: "🗺️", n: "Weg" },
  { href: "/woerter", e: "📒", n: "Wörter" }, { href: "/fortschritt", e: "📈", n: "Fortschritt" },
];

export default function TabBar({ active }: { active: string }) {
  return (
    <nav className="tabs" aria-label="Bereiche">
      {TABS.map(t => <a key={t.href} href={t.href} className={active === t.href ? "on" : ""} aria-current={active === t.href ? "page" : undefined}>
        <span aria-hidden>{t.e}</span>{t.n}</a>)}
    </nav>
  );
}
