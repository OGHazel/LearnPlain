"use client";
import { useVersion } from "@/controllers/useVersion";

export default function VersionInfo() {
  const v = useVersion();
  return (
    <p className="muted small center">Version {v.version}
      {v.content && ` · Inhalte vom ${v.content}`}{v.noContent && " · noch keine Inhalte importiert"}
      {v.mismatch && <><br />⚠️ Backend läuft mit Version {v.mismatch}: beide Teile neu bauen</>}</p>
  );
}
