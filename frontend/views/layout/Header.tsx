"use client";
import { useSession } from "@/controllers/useSession";
import TempoSwitch from "./TempoSwitch";

export default function Header() {
  const { me, logout } = useSession();
  return (
    <header className="top">
      <a href="/" aria-label="Startseite"><b>🇪🇸 <span className="brand">Spanisch</span></b></a>
      {me && <div className="row small">
        <TempoSwitch />
        <span className="muted who">{me.username}</span>
        {me.is_staff && <a className="muted who" href="/admin/">Admin</a>}
        <button onClick={logout} style={{ padding: "4px 10px" }}>Abmelden</button>
      </div>}
    </header>
  );
}
