"use client";
import { useState } from "react";
import { api } from "@/lib/api";

export default function Login() {
  const [u, setU] = useState(""); const [p, setP] = useState(""); const [err, setErr] = useState("");
  async function submit(e: React.FormEvent) {
    e.preventDefault(); setErr("");
    try { await api("/auth/login", { method: "POST", body: { username: u, password: p } }); window.location.href = "/"; }
    catch (ex: any) { setErr(ex.message); }
  }
  return (
    <main>
      <h1>Anmelden</h1>
      <form onSubmit={submit} className="card" style={{ display: "grid", gap: 10 }}>
        <input placeholder="Benutzername" value={u} onChange={e => setU(e.target.value)} autoComplete="username" />
        <input placeholder="Passwort" type="password" value={p} onChange={e => setP(e.target.value)} autoComplete="current-password" />
        {err && <div className="bad small">{err}</div>}
        <button className="primary" type="submit">Los geht's</button>
      </form>
    </main>
  );
}
