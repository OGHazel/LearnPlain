// Lade- und Fehlerzustand für alle Seiten.
export function Loading() { return <p className="muted center" role="status">Lädt …</p>; }

export function Failed({ message, retry }: { message: string; retry: () => void }) {
  return <div className="error" role="alert"><p>{message || "Das hat nicht geklappt."}</p>
    <button className="secondary" onClick={retry}>Nochmal versuchen</button></div>;
}
