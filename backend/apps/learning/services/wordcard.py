"""Wortkarte: ein Wort mit Bedeutung, Beispiel, Gedächtnisstand und allen Formen, fertig zum Anzeigen."""

from apps.content.services import audio, catalog

from . import vocab

PERSONS = ("yo", "tú", "él, ella, usted", "nosotros/-as", "vosotros/-as", "ellos, ellas, ustedes")
DATIVE = ("a mí", "a ti", "a él, ella, usted", "a nosotros/-as", "a vosotros/-as", "a ellos, ellas, ustedes")
COMMAND = ("tú", "usted", "vosotros/-as", "ustedes")
# (Schlüssel, Überschrift, Gruppe, wofür)
TENSES = (
    ("pres", "Präsens", "Gegenwart", "jetzt, immer"),
    ("perf", "Perfecto", "Vergangenheit", "heute, schon einmal"),
    ("indef", "Indefinido", "Vergangenheit", "ayer: abgeschlossen"),
    ("imperf", "Imperfecto", "Vergangenheit", "früher immer, Hintergrund"),
    ("plusc", "Pluscuamperfecto", "Vergangenheit", "noch davor"),
    ("fut", "Futuro", "Zukunft", "wird sein, Vermutung"),
    ("cond", "Condicional", "Zukunft", "würde, höflich"),
    ("subj", "Subjuntivo Präsens", "Subjuntivo", "quiero que …"),
    ("subjimp", "Subjuntivo Imperfecto", "Subjuntivo", "quería que …, si …"),
    ("dat", "Formen", "Formen", ""),
    ("imp", "Imperativ", "Befehl", "tu das!"),
)
NOUN = (("sg", "Einzahl"), ("pl", "Mehrzahl"), ("f", "weiblich"), ("fpl", "weiblich, Mehrzahl"))
ADJ = (("m", "männlich"), ("f", "weiblich"), ("mpl", "männlich, Mehrzahl"), ("fpl", "weiblich, Mehrzahl"))


def sections(wt: str, tab: dict) -> list[dict]:
    """Tabelle aus forms.json als Abschnitte [{title, group, use, rows: [[Person, Form]]}]."""
    if "sg" in tab or ("pl" in tab and wt != "Adj"):
        return [_section("Formen", "Formen", "", [(label, tab.get(k)) for k, label in NOUN])]
    if "mpl" in tab:
        return [_section("Formen", "Formen", "", [(label, tab.get(k)) for k, label in ADJ])]
    out = []
    for key, title, group, use in TENSES:
        if key in tab:
            who = COMMAND if key == "imp" else DATIVE if key == "dat" else PERSONS
            out.append(_section(title, group, use, zip(who, tab[key], strict=True)))
    rest = [("Gerundio", tab.get("ger")), ("Partizip", tab.get("part"))]
    if any(form for _, form in rest):
        out.append(_section("Gerundio und Partizip", "Weitere", "", rest))
    return out


def _section(title, group, use, rows) -> dict:
    return {"title": title, "group": group, "use": use, "rows": [[who, form] for who, form in rows if form]}


def card(user, wid: str) -> dict | None:
    w = catalog.words().get(wid)
    if not w:
        return None
    own = vocab.states(user, [wid]).get(wid, {})
    return {
        "id": wid,
        "es": w["es"],
        "de": w["de"],
        "wt": w["wt"],
        "emoji": w["emoji"],
        "ex": [w["ex_es"], w["ex_de"]],
        "mn": w["mn"],
        "ff": w["ff"],
        "audio": audio.url("word", wid),
        "recognize": own.get("recognize"),
        "produce": own.get("produce"),
        "sections": sections(w["wt"], w["extra"].get("table") or {}),
    }
