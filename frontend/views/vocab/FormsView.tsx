"use client";
// Formen-Trainer: Zeit aussuchen; jede Verb-Zeit-Kombination wächst wie ein Wort.
import { formsHref, useForms } from "@/controllers/useFree";
import { Failed, Loading } from "@/views/layout/Status";
import TabBar from "@/views/layout/TabBar";
import Stages from "./Stages";
import VocabTabs from "./VocabTabs";

export default function FormsView() {
  const f = useForms();
  const d = f.data;
  return (
    <>
      <main>
        <h1>Wörter</h1>
        <VocabTabs active="/woerter/formen" />
        {f.error ? <Failed message={f.error} retry={f.reload} /> : !d ? <Loading /> : <>
          {d.due > 0 && <a className="primary" style={{ textAlign: "center" }} href={formsHref("", "")}>💧 {d.due} fällige {d.due === 1 ? "Form" : "Formen"} üben</a>}
          <p>Such dir eine Zeit aus. Du bekommst Verb und Person und tippst die Form. Akzente zählen hier wirklich.</p>
          <div className="seg" role="group" aria-label="Welche Verben">
            <button className={f.scope === "mine" ? "on" : ""} aria-pressed={f.scope === "mine"} disabled={!d.own} onClick={() => f.setScope("mine")}>Meine Verben ({d.own})</button>
            <button className={f.scope === "all" ? "on" : ""} aria-pressed={f.scope === "all"} onClick={() => f.setScope("all")}>Alle Verben ({d.verbs})</button>
          </div>
          {[...new Set(d.tenses.map(t => t.group))].map(g => <section key={g} className="card" aria-label={g}>
            <h2 className="garden-title">{g}</h2>
            {d.tenses.filter(t => t.group === g).map(t => <a key={t.key} className="vocab-row plain" href={formsHref(t.key, f.scope)}>
              <span className="grow"><b>{t.title}</b><span className="muted small" style={{ display: "block" }}>{t.use}</span></span>
              <Stages stages={t.stages} />{t.due > 0 && <span className="pill">{t.due} fällig</span>}<span aria-hidden>›</span></a>)}
          </section>)}
        </>}
      </main>
      <TabBar active="/woerter" />
    </>
  );
}
