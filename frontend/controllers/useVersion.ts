"use client";
// Welche Version läuft hier? Frontend, Backend und Stand der Inhalte.
import { useEffect, useState } from "react";
import { APP_VERSION, type ServerVersion } from "@/models/version";
import { serverVersion } from "@/services/version";

export const short = (v: string) => v.replace(/^(\d+\.\d+)\.0$/, "$1");   // 1.0.0 -> 1.0

export function useVersion() {
  const [server, setServer] = useState<ServerVersion | null>(null);
  useEffect(() => { serverVersion().then(setServer, () => {}); }, []);   // nur Anzeige: ohne Antwort bleibt die eigene Version
  const content = server?.content ? new Date(server.content).toLocaleString("de-DE", { dateStyle: "medium", timeStyle: "short" }) : null;
  return { version: short(APP_VERSION), content, noContent: !!server && !server.content,
           mismatch: server && server.version !== APP_VERSION ? short(server.version) : null };
}
