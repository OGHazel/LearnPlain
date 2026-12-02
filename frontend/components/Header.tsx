"use client";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";

// Zeigt Nutzer, Admin-Link nur für das Admin-Konto, und Abmelden.
export default function Header() {
  const [me, setMe] = useState<{ username: string; is_staff: boolean } | null>(null);
  useEffect(() => {
    fetch("/api/auth/me", { credentials: "same-origin" }).then(r => (r.ok ? r.json() : null)).then(setMe).catch(() => {});
  }, []);
  async function logout() { await api("/auth/logout", { method: "POST" }); window.location.href = "/login"; }
  return (
    <header className="top">
      <a href="/"><b>🇪🇸 Spanisch</b></a>
      {me && <div className="row small">
        <span className="muted">{me.username}</span>
        {me.is_staff && <a className="muted" href="/admin/">Admin</a>}
        <button onClick={logout} style={{ padding: "4px 10px" }}>Abmelden</button>
      </div>}
    </header>
  );
}
