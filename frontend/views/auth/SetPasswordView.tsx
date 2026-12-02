"use client";
import { useSetPassword } from "@/controllers/useSetPassword";

export default function SetPasswordView({ uid, token }: { uid: string; token: string }) {
  const c = useSetPassword(uid, token);
  if (c.state === "check") return <p className="muted">Link wird geprüft …</p>;
  if (c.state === "bad") return <div className="card">Dieser Link ist ungültig, abgelaufen oder wurde schon benutzt. Bitte den Admin um einen neuen.</div>;
  return (
    <form onSubmit={c.submit} className="card" style={{ display: "grid", gap: 10 }}>
      <div>Benutzername: <b>{c.username}</b></div>
      <input type="password" placeholder="Neues Passwort (mind. 10 Zeichen)" value={c.p1} onChange={e => c.setP1(e.target.value)} autoComplete="new-password" />
      <input type="password" placeholder="Passwort wiederholen" value={c.p2} onChange={e => c.setP2(e.target.value)} autoComplete="new-password" />
      {c.error && <div className="bad small">{c.error}</div>}
      <button className="primary" type="submit">Passwort speichern</button>
    </form>
  );
}
