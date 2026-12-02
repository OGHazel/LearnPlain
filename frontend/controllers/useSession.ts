"use client";
// Controller für die Kopfzeile: wer ist angemeldet, abmelden.
import { useEffect, useState } from "react";
import type { Me } from "@/models";
import * as auth from "@/services/auth";

export function useSession() {
  const [me, setMe] = useState<Me | null>(null);
  useEffect(() => { auth.me().then(setMe).catch(() => setMe(null)); }, []);
  async function logout() { await auth.logout(); window.location.href = "/login"; }
  return { me, logout };
}
