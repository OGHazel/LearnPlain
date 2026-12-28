// Bereiche unter „Wörter“
const TABS = [
  { href: "/woerter", n: "Mein Heft" }, { href: "/woerter/entdecken", n: "Entdecken" },
  { href: "/woerter/formen", n: "Formen" }, { href: "/woerter/stapel", n: "Stapel" },
];

export default function VocabTabs({ active }: { active: string }) {
  return <nav className="seg" aria-label="Wörter und mehr">
    {TABS.map(t => <a key={t.href} href={t.href} className={t.href === active ? "on" : ""} aria-current={t.href === active ? "page" : undefined}>{t.n}</a>)}
  </nav>;
}
