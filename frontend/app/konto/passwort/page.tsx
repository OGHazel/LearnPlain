"use client";
import { Suspense, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { api } from "@/lib/api";

// Ziel des Einladungs- bzw. Passwort-Links aus der E-Mail.
function SetPassword() {
  const q = useSearchParams();
  const uid = q.get("uid") || ""; const token = q.get("token") || "";
  const [state, setState] = useState<"check" | "ok" | "bad">("check");
  const [user, setUser] = useState(""); const [p1, setP1] = useState(""); const [p2, setP2] = useState(""); const [err, setErr] = useState("");

  useEffect(() => {
    api<{ valid: boolean; username: string }>("/auth/check-token", { method: "POST", body: { uid, token } })
      .then(r => { setState(r.valid ? "ok" : "bad"); setUser(r.username || ""); })
      .catch(() => setState("bad"));
  }, [uid, token]);

  async function submit(e: React.FormEvent) {
    e.preventDefault(); setErr("");
    if (p1 !== p2) return setErr("Die Passwörter stimmen nicht überein.");
    try { await api("/auth/set-password", { method: "POST", body: { uid, token, password: p1 } }); window.location.href = "/"; }
    catch (ex: any) { setErr(ex.message); }
  }

  if (state === "check") return <p className="muted">Link wird geprüft …</p>;
  if (state === "bad") return <div className="card">Dieser Link ist ungültig, abgelaufen oder wurde schon benutzt. Bitte den Admin um einen neuen.</div>;
  return (
    <form onSubmit={submit} className="card" style={{ display: "grid", gap: 10 }}>
      <div>Benutzername: <b>{user}</b></div>
      <input type="password" placeholder="Neues Passwort (mind. 10 Zeichen)" value={p1} onChange={e => setP1(e.target.value)} autoComplete="new-password" />
      <input type="password" placeholder="Passwort wiederholen" value={p2} onChange={e => setP2(e.target.value)} autoComplete="new-password" />
      {err && <div className="bad small">{err}</div>}
      <button className="primary" type="submit">Passwort speichern</button>
    </form>
  );
}

export default function Page() {
  return <main><h1>Passwort festlegen</h1><Suspense fallback={<p className="muted">…</p>}><SetPassword /></Suspense></main>;
}
