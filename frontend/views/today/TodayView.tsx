"use client";
import { useSpeakingSwitch } from "@/controllers/useSpeaking";
import { useToday } from "@/controllers/useToday";
import { CHAPTERS, words } from "@/models";
import TabBar from "@/views/layout/TabBar";
import { Failed, Loading } from "@/views/layout/Status";

const WEEKDAYS = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"];

export default function TodayView() {
  const { data, error, reload } = useToday();
  const mic = useSpeakingSwitch();
  return (
    <>
      <main>
        {error ? <Failed message={error} retry={reload} /> : !data ? <Loading /> : <>
          <div className="muted small center">Tag {data.day_no} · Woche {Math.ceil(data.day_no / 7)}</div>
          <div className="hero">
            {data.done ? <>
              <div className="ring" style={{ background: "conic-gradient(#2e7d32 100%, #e6e2da 0)" }}>
                <div className="ring-inner"><div className="big">✅</div><div className="lbl" style={{ color: "#2e7d32" }}>Geschafft!</div></div>
              </div>
              <p>Für heute ist alles erledigt. ¡Muy bien!</p>
              <p className="muted">Morgen: {data.due_tomorrow} Wiederholungen</p>
              {data.plan.due_words + data.plan.more_words > 0 && <p><a href="/woerter">💧 Noch Lust? {words(data.plan.due_words + data.plan.more_words)} im Wortgarten üben</a></p>}
            </> : <>
              <a className="ring" href="/lernen" aria-label="Heute lernen" style={{ background: "conic-gradient(#c0392b 100%, #e6e2da 0)" }}>
                <div className="ring-inner"><div className="big">▶️</div><div className="lbl">Heute lernen</div><div className="muted small">ca. 15 Min</div></div>
              </a>
              <p><b>{data.plan.label}</b></p>
              {data.plan.due > 0 && <p className="muted">{data.plan.due} Wiederholungen</p>}
              {data.plan.more_words > 0 && <p className="small"><a href="/woerter">💧 {data.plan.more_words} {data.plan.more_words === 1 ? "weiteres Wort wartet" : "weitere Wörter warten"} im Wortgarten</a></p>}
              <div className="chapters-preview">
                {data.plan.chapters.map(c => <div key={c}><span aria-hidden>{CHAPTERS[c].e}</span>{CHAPTERS[c].n}</div>)}
              </div>
            </>}
          </div>
          <button className="linkbtn small" onClick={mic.toggle} aria-pressed={mic.on}>
            {mic.on ? "🎤 Sprechen ist an – tippen, um ohne Mikrofon zu lernen" : "🔇 Ohne Mikrofon – tippen, um Sprechen einzuschalten"}</button>
          {data.free.forms > 0 && <p className="small center"><a href="/woerter/formen">💧 {data.free.forms} {data.free.forms === 1 ? "Verbform ist" : "Verbformen sind"} fällig</a></p>}
          {data.free.decks > 0 && <p className="small center"><a href="/woerter/stapel">💧 {data.free.decks} {data.free.decks === 1 ? "Karte ist" : "Karten sind"} in deinen Stapeln fällig</a></p>}
          {data.scenario && <a className="card scn-next" href={`/lernen?art=scenario&szenario=${encodeURIComponent(data.scenario.id)}`}>
            <span aria-hidden>{data.scenario.emoji}</span> Weiter mit <b>{data.scenario.title}</b>
            <div className="muted small">Einheit {data.scenario.unit + 1} von {data.scenario.units}: {data.scenario.next}</div>
          </a>}
          <div className="card">
            <div className="row"><b className="grow">Wochenziel</b><span className="muted">{data.week.count} von {data.week.goal} {data.week.count >= data.week.goal ? "🎉" : "☀️"}</span></div>
            <div className="week">
              {data.week.days.map((d, k) => <div key={d.date}><span aria-hidden>{d.learned ? "☀️" : d.today ? "🔆" : "◽"}</span>
                {WEEKDAYS[k]}<span className="sr-only">{d.learned ? " gelernt" : ""}</span></div>)}
            </div>
          </div>
        </>}
      </main>
      <TabBar active="/" />
    </>
  );
}
