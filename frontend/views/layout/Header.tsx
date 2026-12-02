"use client";
import { useSession } from "@/controllers/useSession";

export default function Header() {
  const { me, logout } = useSession();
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
