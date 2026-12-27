"use client";
import { useLogin } from "@/controllers/useLogin";
import VersionInfo from "@/views/layout/VersionInfo";

export default function LoginView() {
  const c = useLogin();
  return (
    <main>
      <h1>Anmelden</h1>
      <form onSubmit={c.submit} className="card" style={{ display: "grid", gap: 10 }}>
        <input placeholder="Benutzername" value={c.username} onChange={e => c.setUsername(e.target.value)} autoComplete="username" />
        <input placeholder="Passwort" type="password" value={c.password} onChange={e => c.setPassword(e.target.value)} autoComplete="current-password" />
        {c.error && <div className="bad small">{c.error}</div>}
        <button className="primary" type="submit">Los geht's</button>
      </form>
      <VersionInfo />
    </main>
  );
}
