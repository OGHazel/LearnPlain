"use client";
// Controller für den Einladungs- bzw. Passwort-Link aus der E-Mail.
import { useEffect, useState } from "react";
import * as auth from "@/services/auth";

export function useSetPassword(uid: string, token: string) {
  const [state, setState] = useState<"check" | "ok" | "bad">("check");
  const [username, setUsername] = useState("");
  const [p1, setP1] = useState(""); const [p2, setP2] = useState(""); const [error, setError] = useState("");

  useEffect(() => {
    auth.checkLink(uid, token)
      .then(r => { setState(r.valid ? "ok" : "bad"); setUsername(r.username || ""); })
      .catch(() => setState("bad"));
  }, [uid, token]);

  async function submit(e: React.FormEvent) {
    e.preventDefault(); setError("");
    if (p1 !== p2) return setError("Die Passwörter stimmen nicht überein.");
    try { await auth.setPassword(uid, token, p1); window.location.href = "/"; }
    catch (ex: any) { setError(ex.message); }
  }
  return { state, username, p1, setP1, p2, setP2, error, submit };
}
