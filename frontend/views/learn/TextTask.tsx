"use client";
// Eintippen: Grammatik (type), Regelkarte (review), Wort sagen (vtype), Synonym (vsyn), Verbform (form), Lücke (cloze).
import { useTextInput } from "@/controllers/learn/taskState";
import EsText from "@/views/layout/EsText";
import { AccentBar, FeedbackBox, type TaskProps } from "./parts";

export default function TextTask(p: TaskProps & { kind: string }) {
  const t = useTextInput();
  const it = p.item;
  const locked = !!p.last?.done;
  async function submit() {
    if (!t.value.trim() || p.busy || locked) return;
    const r = await p.send({ text: t.value });
    if (r && !r.done) t.select();
  }
  const german = p.kind === "cloze";   // Stapelkarten sind kein Spanisch: nichts antippen, keine Akzente
  const prompt = german ? it.q : p.kind === "form" ? <>{it.emoji} <b lang="es">{it.es}</b> <span className="muted">{it.de.join(", ")}</span></>
    : p.kind === "review" ? it.p : p.kind === "vtype" ? `${it.emoji ?? ""} ${it.de?.join(", ")}`
    : p.kind === "vsyn" ? <>Ein anderes Wort für „<EsText text={it.es} speak={p.speak} />“?</> : <EsText text={it.s} speak={p.speak} />;
  return (
    <div>
      <div className="prompt">{prompt}</div>
      {p.kind === "form" && <div className="form-ask"><b lang="es">{it.who}</b> · {it.tense}<div className="muted small">{it.use}</div></div>}
      {it.h && <div className="muted">({it.h})</div>}
      {p.kind === "review" && it.src && <div className="muted small">aus {it.src === "deinen Fehlern" ? "deinen Fehlern" : `Lektion ${Number(String(it.src).slice(1))}`}</div>}
      <form onSubmit={e => { e.preventDefault(); submit(); }} style={{ marginTop: 10 }}>
        <input ref={t.ref} type="text" autoFocus autoComplete="off" autoCapitalize="off" spellCheck={false} lang={german ? undefined : "es"}
          aria-label="Deine Antwort" value={t.value} disabled={locked} onChange={e => t.setValue(e.target.value)} />
        {!german && <AccentBar insert={t.insert} />}
        {!p.test && it.help && !locked && <div className="muted small" style={{ marginTop: 6 }}>Tipp: beginnt mit „{it.help.first}“ ({it.help.len} Zeichen)</div>}
        {!locked && <button className="primary" disabled={!t.value.trim() || p.busy}>Prüfen (Enter)</button>}
      </form>
      <FeedbackBox last={p.last} cont={p.cont} />
    </div>
  );
}
