#!/usr/bin/env python3
"""
Aussprache-Server für die Spanisch-App (läuft lokal, offline nach dem ersten Modell-Download).

Was er kann
  /api/assess  Satz Laut für Laut prüfen (Wav2Vec2-Lauterkennung + spanische Lautregeln)
  /api/pair    Minimalpaar: Welches der beiden Wörter wurde gesagt? (pero / perro)
  /api/stt     Freie Spracherkennung für Rollenspiele (optional, faster-whisper)
  /            liefert die App selbst aus (Mikrofon funktioniert auf http://localhost)

Installation (einmalig, Python 3.10+):
  pip install fastapi uvicorn python-multipart numpy transformers huggingface_hub
  pip install torch --index-url https://download.pytorch.org/whl/cu124     # mit NVIDIA-GPU
  pip install faster-whisper                                                # optional, für 🎤 im Rollenspiel

Start:
  python pron_server.py                       # dann http://localhost:8765 im Browser öffnen
  python pron_server.py --test satz.wav "Hola, ¿qué tal?"   # einen Satz direkt prüfen
  python pron_server.py --g2p "El perro come jamón."        # nur die erwartete Lautschrift zeigen

Vom Handy aus braucht der Browser HTTPS, z. B. mit mkcert:
  mkcert 192.168.178.20 localhost
  python pron_server.py --host 0.0.0.0 --ssl-cert 192.168.178.20+1.pem --ssl-key 192.168.178.20+1-key.pem
"""

import argparse
import io
import json
import os
import re
import sys
import threading
import unicodedata
import wave

import numpy as np

MODEL_ID = os.environ.get("PRON_MODEL", "facebook/wav2vec2-xlsr-53-espeak-cv-ft")
APP_DIR = os.path.dirname(os.path.abspath(__file__))
SR = 16000

# =====================================================================
# 1. Spanisch -> erwartete Laute (regelbasiert, mit Buchstaben-Zuordnung)
#    Kastilisch (θ für z/ce/ci); seseo wird beim Prüfen akzeptiert.
# =====================================================================
VOWELS = set("aeiou")
ACCENTED = {"á": "a", "é": "e", "í": "i", "ó": "o", "ú": "u"}
FRONT = set("eiéí")


def g2p_word(word):
    """Ein Wort -> Liste von Segmenten {g: Buchstaben, ph: Laut oder None (stumm), st: betont}."""
    w = word.lower()
    n = len(w)
    out = []
    i = 0

    def at(k):
        return w[k] if 0 <= k < n else ""

    def is_vowel(ch):
        return ch in VOWELS or ch in ACCENTED or ch == "ü"

    while i < n:
        c, c2, nx = w[i], w[i : i + 2], at(i + 1)
        if c2 == "ch":
            out.append({"g": "ch", "ph": "tʃ"})
            i += 2
            continue
        if c2 == "ll":
            out.append({"g": "ll", "ph": "ʝ"})
            i += 2
            continue
        if c2 == "rr":
            out.append({"g": "rr", "ph": "r"})
            i += 2
            continue
        if c2 in ("qu", "gu") and at(i + 2) in FRONT and at(i + 2):
            out.append({"g": c2, "ph": "k" if c == "q" else "g"})
            i += 2
            continue
        if c2 == "gü":
            out.append({"g": "g", "ph": "g"})
            out.append({"g": "ü", "ph": "w"})
            i += 2
            continue
        if c == "c":
            out.append({"g": "c", "ph": "θ" if nx and nx in FRONT else "k"})
            i += 1
            continue
        if c == "g":
            out.append({"g": "g", "ph": "x" if nx and nx in FRONT else "g"})
            i += 1
            continue
        if c == "z":
            out.append({"g": "z", "ph": "θ"})
            i += 1
            continue
        if c == "j":
            out.append({"g": "j", "ph": "x"})
            i += 1
            continue
        if c == "h":
            out.append({"g": "h", "ph": None})
            i += 1
            continue
        if c == "v":
            out.append({"g": "v", "ph": "b"})
            i += 1
            continue
        if c == "ñ":
            out.append({"g": "ñ", "ph": "ɲ"})
            i += 1
            continue
        if c == "x":
            out.append({"g": "x", "ph": "k"})
            out.append({"g": "", "ph": "s"})
            i += 1
            continue
        if c == "y":
            if n == 1:
                out.append({"g": "y", "ph": "i"})
            elif i == n - 1 and is_vowel(at(i - 1)):
                out.append({"g": "y", "ph": "j"})
            else:
                out.append({"g": "y", "ph": "ʝ"})
            i += 1
            continue
        if c == "r":
            trill = i == 0 or at(i - 1) in ("n", "l", "s")
            out.append({"g": "r", "ph": "r" if trill else "ɾ"})
            i += 1
            continue
        if c in ACCENTED:
            out.append({"g": c, "ph": ACCENTED[c], "st": True})
            i += 1
            continue
        if c in ("i", "u"):
            glide = (is_vowel(at(i - 1)) and at(i - 1) not in ("i", "u")) or (is_vowel(nx) and nx not in ("i", "u"))
            if c == "u" and glide and is_vowel(nx):
                out.append({"g": c, "ph": "w"})
            elif c == "i" and glide and is_vowel(nx):
                out.append({"g": c, "ph": "j"})
            else:
                out.append({"g": c, "ph": c})
            i += 1
            continue
        if c in "aeo":
            out.append({"g": c, "ph": c})
            i += 1
            continue
        if c == "w":
            out.append({"g": "w", "ph": "w"})
            i += 1
            continue
        if c in "bdfklmnpst":
            out.append({"g": c, "ph": c})
            i += 1
            continue
        out.append({"g": c, "ph": None})
        i += 1  # unbekannt: anzeigen, nicht prüfen
    return out


WORD_RE = re.compile(r"[^\W\d_]+", re.UNICODE)


def g2p_text(text):
    """Text -> (Wörter, Liste erwarteter Laute mit Verweis auf Wort/Segment)."""
    words = []
    expected = []
    for wi, m in enumerate(WORD_RE.finditer(text)):
        segs = g2p_word(m.group(0))
        # Buchstaben der Originalschreibung (mit Großbuchstaben) wieder zuordnen
        orig, pos = m.group(0), 0
        for s in segs:
            s["show"] = orig[pos : pos + len(s["g"])]
            pos += len(s["g"])
        hpre = False
        for si, s in enumerate(segs):
            if s["ph"] is None:
                hpre = s["g"] == "h"
                continue
            nxt = next((t["ph"] for t in segs[si + 1 :] if t["ph"]), None)
            expected.append(
                {
                    "ph": s["ph"],
                    "wi": wi,
                    "si": si,
                    "hpre": hpre,
                    "g": s["g"],
                    "next": nxt,
                    "first": not any(e["wi"] == wi for e in expected),
                }
            )
            hpre = False
        words.append({"w": orig, "segs": segs})
    return words, expected


def ipa_of(expected):
    out, last = [], None
    for e in expected:
        if last is not None and e["wi"] != last:
            out.append(" ")
        out.append(e["ph"])
        last = e["wi"]
    return "".join(out)


# =====================================================================
# 2. Modell-Laute vereinheitlichen
# =====================================================================
CANON = set("a e i o u ə p b t d k g f θ s z x h tʃ ts ʃ m n ɲ l ʝ j w ɾ r R ɹ ç y ø".split())
TOKMAP = {
    "β": "b",
    "v": "b",
    "ð": "d",
    "ɣ": "g",
    "ɡ": "g",
    "ŋ": "n",
    "ɱ": "m",
    "ʎ": "ʝ",
    "ɟʝ": "ʝ",
    "ɟ": "ʝ",
    "dʒ": "ʝ",
    "ʒ": "ʝ",
    "χ": "x",
    "ɛ": "e",
    "ɔ": "o",
    "ɑ": "a",
    "æ": "a",
    "ä": "a",
    "ɪ": "i",
    "ʊ": "u",
    "ɨ": "i",
    "ɐ": "ə",
    "ɜ": "ə",
    "ʁ": "R",
    "ʀ": "R",
    "ʋ": "b",
    "œ": "ø",
    "ʏ": "y",
    "ɒ": "o",
    "ɯ": "u",
    "ɫ": "l",
    "ɾ̃": "ɾ",
    "c": "k",
    "q": "k",
    "ʔ": "",
}
DROP_CHARS = set("ˈˌːˑʰʲʷ˞ʼ͡‿")
MULTI = ["tʃ", "ts", "ɟʝ", "dʒ"]


def norm_token(tok):
    t = unicodedata.normalize("NFD", tok)
    t = "".join(ch for ch in t if unicodedata.category(ch) != "Mn" and ch not in DROP_CHARS)
    t = unicodedata.normalize("NFC", t)
    if not t:
        return []
    if t in TOKMAP:
        return [TOKMAP[t]] if TOKMAP[t] else []
    if t in CANON:
        return [t]
    out, k = [], 0
    while k < len(t):
        piece = next((m for m in MULTI if t.startswith(m, k)), t[k])
        k += len(piece)
        piece = TOKMAP.get(piece, piece)
        if piece:
            out.append(piece)
    return out


# =====================================================================
# 3. Abgleich erwartet <-> gehört und Bewertung
# =====================================================================
V = set("aeiouə")
CLOSE = [
    {"θ", "s"},
    {"i", "j"},
    {"u", "w"},
    {"x", "h"},
    {"x", "ç"},
    {"r", "ɾ"},
    {"ʝ", "j"},
    {"s", "z"},
    {"ɲ", "n"},
    {"tʃ", "ʃ"},
    {"θ", "ts"},
    {"e", "ə"},
    {"a", "ə"},
    {"o", "ə"},
    {"ɾ", "R"},
    {"r", "R"},
    {"ɾ", "ɹ"},
    {"r", "ɹ"},
    {"ɾ", "l"},
    {"ɾ", "d"},
    {"e", "i"},
    {"o", "u"},
    {"b", "f"},
    {"x", "k"},
]
CLOSE = [frozenset(c) for c in CLOSE]


def sub_cost(e, g):
    if e == g:
        return 0.0
    if frozenset((e, g)) in CLOSE:
        return 0.4
    if e in V and g in V:
        return 0.7
    if e not in V and g not in V:
        return 0.85
    return 1.3


def align(exp, got):
    """Gewichtete Levenshtein-Zuordnung. Rückgabe: Liste (i_exp|None, j_got|None)."""
    n, m = len(exp), len(got)
    D = np.zeros((n + 1, m + 1))
    D[:, 0] = np.arange(n + 1) * 1.0
    D[0, :] = np.arange(m + 1) * 0.8
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            D[i, j] = min(D[i - 1, j - 1] + sub_cost(exp[i - 1], got[j - 1]), D[i - 1, j] + 1.0, D[i, j - 1] + 0.8)
    i, j, path = n, m, []
    while i > 0 or j > 0:
        if i > 0 and j > 0 and abs(D[i, j] - (D[i - 1, j - 1] + sub_cost(exp[i - 1], got[j - 1]))) < 1e-9:
            path.append((i - 1, j - 1))
            i -= 1
            j -= 1
        elif i > 0 and abs(D[i, j] - (D[i - 1, j] + 1.0)) < 1e-9:
            path.append((i - 1, None))
            i -= 1
        else:
            path.append((None, j - 1))
            j -= 1
    return path[::-1]


VOICED = set("bdgmnlrɾʝ")


def judge(e, g):
    """(Punkte 0..1, Baustelle oder None, Hinweis oder None) für erwarteten Laut e und gehörten Laut g."""
    p = e["ph"]
    if g == p:
        return 1.0, None, None
    if g is None:
        return 0.0, "aus", None
    if p == "θ" and g == "s":
        return 1.0, None, "seseo"
    if (p, g) in {("ʝ", "j"), ("ʝ", "ʃ"), ("i", "j"), ("j", "i"), ("u", "w"), ("w", "u"), ("ɾ", "r"), ("s", "z")}:
        if not (p == "s" and g == "z" and (e["next"] in V or e["next"] is None)):
            return 1.0, None, None
    if p == "r" and g in ("ɾ", "l", "d"):
        return 0.4, "rr", None
    if p in ("r", "ɾ") and g in ("R", "ɹ", "x", "ç", "h"):
        return 0.2, "r", None
    if p == "ɾ" and g in ("l", "d"):
        return 0.5, "r", None
    if p == "x" and g in ("h", "k", "ç", "j", "ʝ", "g"):
        return (0.5 if g == "h" else 0.2), "j", None
    if p in V and (g in V or g in ("y", "ø")):
        return 0.5, "vok", None
    if p == "ɲ" and g in ("n", "j", "m"):
        return 0.3, "nn", None
    if p == "θ" and g in ("ts", "t"):
        return 0.3, "z", None
    if p == "s" and g in ("z", "ʃ"):
        return 0.5, "s", None
    if p == "b" and e["g"] == "v" and g in ("f", "w"):
        return 0.3, "v", None
    if p == "tʃ" and g in ("ʃ", "t", "ts"):
        return 0.4, "ch", None
    return 0.0, "sub", None


SOUND_OF = {"r": "rr", "ɾ": "r", "x": "j", "ɲ": "nn", "θ": "z", "tʃ": "ch"}


def assess_phones(text, heard):
    """Kern der Bewertung – unabhängig vom Modell testbar. heard: Liste vereinheitlichter Laute."""
    words, expected = g2p_text(text)
    exp = [e["ph"] for e in expected]
    path = align(exp, heard) if exp else []
    res = [{"score": 1.0, "issue": None, "got": None, "note": None} for _ in expected]
    seen_got = [False] * len(expected)
    inserts = []  # (vor erwartetem Index k, Laut)
    h_marks = []  # gesprochenes stummes h: (Wort, Segment)
    last_i = -1
    for ie, jg in path:
        if ie is not None:
            g = heard[jg] if jg is not None else None
            sc, iss, note = judge(expected[ie], g)
            res[ie] = {"score": sc, "issue": iss, "got": g, "note": note}
            seen_got[ie] = jg is not None
            last_i = ie
        else:
            inserts.append((last_i + 1, heard[jg]))
    # eingefügte Laute: typisch deutsche Fehler
    for k, g in inserts:
        if k < len(expected) and expected[k]["hpre"] and g in ("h", "x", "ç"):
            h_marks.append((expected[k]["wi"], expected[k]["si"] - 1))
        elif 0 < k <= len(expected) and expected[k - 1]["g"] in ("qu", "gu") and g in ("w", "u"):
            res[k - 1] = {
                "score": min(res[k - 1]["score"], 0.4),
                "issue": "qu",
                "got": (res[k - 1]["got"] or "") + "w",
                "note": None,
            }
        elif (
            0 < k
            and g == "ə"
            and (k == len(expected) or expected[k]["wi"] != expected[k - 1]["wi"])
            and expected[k - 1]["ph"] not in V
        ):
            pass  # angehängtes Schwa nach Konsonant: tolerieren
    # Rückgabe pro Wort / Segment
    checked = {"vok"}
    for w in words:
        if any(s["g"] == "h" and s["ph"] is None for s in w["segs"]):
            checked.add("h")
        if any(s["g"] == "v" for s in w["segs"]):
            checked.add("v")
        if any(s["g"] in ("qu", "gu") for s in w["segs"]):
            checked.add("qu")
    issues = []
    for k, e in enumerate(expected):
        if e["ph"] in SOUND_OF:
            checked.add(SOUND_OF[e["ph"]])
        if e["ph"] == "s" and (e["next"] in V):
            checked.add("s")
        seg = words[e["wi"]]["segs"][e["si"]]
        r = res[k]
        seg.update({"exp": e["ph"], "got": r["got"], "score": r["score"], "issue": r["issue"], "note": r["note"]})
        if r["issue"] and r["issue"] != "sub":
            issues.append(
                {"id": r["issue"], "word": words[e["wi"]]["w"], "g": seg["show"], "exp": e["ph"], "got": r["got"]}
            )
        elif r["issue"] == "sub":
            issues.append({"id": "sub", "word": words[e["wi"]]["w"], "g": seg["show"], "exp": e["ph"], "got": r["got"]})
    for wi, si in h_marks:
        seg = words[wi]["segs"][si]
        seg.update({"exp": None, "got": "h", "score": 0.3, "issue": "h", "note": None})
        issues.append({"id": "h", "word": words[wi]["w"], "g": seg["show"], "exp": "∅", "got": "h"})
    out_words = []
    for w in words:
        scored = [s["score"] for s in w["segs"] if "score" in s]
        ws = float(np.mean(scored)) if scored else 1.0
        out_words.append(
            {
                "w": w["w"],
                "score": round(ws, 2),
                "status": "g" if ws >= 0.85 else "y" if ws >= 0.55 else "r",
                "segs": [
                    {
                        "g": s["show"],
                        "exp": s.get("exp"),
                        "got": s.get("got"),
                        "ok": s.get("score", 1) >= 0.85,
                        "issue": s.get("issue"),
                        "note": s.get("note"),
                    }
                    for s in w["segs"]
                ],
            }
        )
    allsc = [r["score"] for r in res] + [0.3] * len(h_marks)
    score = round(100 * float(np.mean(allsc))) if allsc else 0
    notes = sorted({r["note"] for r in res if r["note"]})
    return {
        "score": score,
        "expected": ipa_of(expected),
        "heard": "".join(heard),
        "words": out_words,
        "issues": issues,
        "checked": sorted(checked - {"aus"}),
        "notes": notes,
    }


# =====================================================================
# 4. Modell (Wav2Vec2, CTC, Laute im espeak-Stil)
# =====================================================================
PH2TOK = {"g": ["ɡ", "g"], "ʝ": ["ʝ", "ɟʝ", "j"], "tʃ": ["tʃ", "t͡ʃ"], "b": ["b", "β"], "d": ["d", "ð"], "x": ["x", "χ"]}


class PhoneModel:
    def __init__(self, device):
        import torch
        from huggingface_hub import hf_hub_download
        from transformers import Wav2Vec2FeatureExtractor, Wav2Vec2ForCTC

        self.torch = torch
        self.device = device
        self.fe = Wav2Vec2FeatureExtractor.from_pretrained(MODEL_ID)
        self.m = Wav2Vec2ForCTC.from_pretrained(MODEL_ID).to(device).eval()
        if device == "cuda":
            self.m = self.m.half()
        with open(hf_hub_download(MODEL_ID, "vocab.json"), encoding="utf-8") as f:
            vocab = json.load(f)
        if vocab and isinstance(next(iter(vocab.values())), dict):
            vocab = next(iter(vocab.values()))
        self.tok2id = vocab
        self.id2tok = {v: k for k, v in vocab.items()}
        self.blank = self.m.config.pad_token_id if self.m.config.pad_token_id is not None else 0
        self.special = {k for k in vocab if k.startswith("<") or k in ("|", " ")}

    def logprobs(self, audio):
        t = self.torch
        x = self.fe(audio, sampling_rate=SR, return_tensors="pt").input_values.to(self.device)
        if self.device == "cuda":
            x = x.half()
        with t.inference_mode():
            lg = self.m(x).logits[0].float()
        return t.log_softmax(lg, dim=-1)

    def decode(self, lp):
        ids = lp.argmax(-1).tolist()
        raw, prev = [], None
        for i in ids:
            if i != prev and i != self.blank:
                tok = self.id2tok.get(i, "")
                if tok and tok not in self.special:
                    raw.append(tok)
            prev = i
        phones = []
        for tok in raw:
            phones.extend(norm_token(tok))
        return raw, phones

    def ids_for(self, phones):
        out = []
        for p in phones:
            cand = PH2TOK.get(p, [p])
            tid = next((self.tok2id[c] for c in cand if c in self.tok2id), None)
            if tid is None:
                return None
            out.append(tid)
        return out

    def ctc_cost(self, lp, ids):
        t = self.torch
        loss = t.nn.functional.ctc_loss(
            lp.unsqueeze(1),
            t.tensor([ids]),
            t.tensor([lp.shape[0]]),
            t.tensor([len(ids)]),
            blank=self.blank,
            reduction="sum",
            zero_infinity=True,
        )
        return float(loss) / max(1, len(ids))


def read_wav(data):
    with wave.open(io.BytesIO(data), "rb") as w:
        rate, ch, sw = w.getframerate(), w.getnchannels(), w.getsampwidth()
        frames = w.readframes(w.getnframes())
    if sw != 2:
        raise ValueError("Bitte 16-bit-WAV senden.")
    a = np.frombuffer(frames, dtype=np.int16).astype(np.float32) / 32768.0
    if ch > 1:
        a = a.reshape(-1, ch).mean(axis=1)
    if rate != SR:
        n = int(len(a) * SR / rate)
        a = np.interp(np.linspace(0, len(a) - 1, n), np.arange(len(a)), a).astype(np.float32)
    # Stille am Rand abschneiden
    env = np.convolve(np.abs(a), np.ones(400) / 400, mode="same")
    thr = max(0.01, env.max() * 0.08) if len(env) else 0
    idx = np.where(env > thr)[0]
    if len(idx):
        a = a[max(0, idx[0] - 2400) : idx[-1] + 2400]
    if len(a) < SR * 0.25 or np.sqrt(np.mean(a**2)) < 0.003:
        raise ValueError("Ich habe nichts gehört – bitte etwas lauter oder näher am Mikrofon sprechen.")
    return a


STATE = {
    "model": None,
    "status": "lädt",
    "error": None,
    "stt": None,
    "stt_status": "aus",
    "device": "cpu",
    "lock": threading.Lock(),
}


def load_model(device):
    try:
        STATE["model"] = PhoneModel(device)
        STATE["status"] = "bereit"
        print(f"✅ Lautmodell bereit ({MODEL_ID} auf {device})", flush=True)
    except Exception as ex:  # noqa: BLE001
        STATE["status"] = "fehler"
        STATE["error"] = str(ex)
        print("❌ Lautmodell konnte nicht geladen werden:", ex, flush=True)


def get_stt(size):
    if STATE["stt"] is None and STATE["stt_status"] not in ("fehlt", "fehler"):
        try:
            from faster_whisper import WhisperModel

            dev = STATE["device"]
            STATE["stt"] = WhisperModel(size, device=dev, compute_type="float16" if dev == "cuda" else "int8")
            STATE["stt_status"] = "bereit"
        except ImportError:
            STATE["stt_status"] = "fehlt"
        except Exception as ex:  # noqa: BLE001
            STATE["stt_status"] = "fehler"
            STATE["error"] = str(ex)
    return STATE["stt"]


def run_assess(text, audio):
    m = STATE["model"]
    lp = m.logprobs(audio)
    raw, phones = m.decode(lp)
    out = assess_phones(text, phones)
    out["raw"] = " ".join(raw)
    return out


def run_pair(a, b, audio):
    m = STATE["model"]
    lp = m.logprobs(audio)
    raw, phones = m.decode(lp)
    pa = [e["ph"] for e in g2p_text(a)[1]]
    pb = [e["ph"] for e in g2p_text(b)[1]]
    ia, ib = m.ids_for(pa), m.ids_for(pb)
    if ia and ib:
        ca, cb = m.ctc_cost(lp, ia), m.ctc_cost(lp, ib)
        method = "ctc"
    else:

        def dist(exp):
            return sum(
                sub_cost(exp[i], phones[j]) if i is not None and j is not None else 1.0 for i, j in align(exp, phones)
            )

        ca, cb = dist(pa), dist(pb)
        method = "abgleich"
    diff = cb - ca
    conf = float(1 / (1 + np.exp(-abs(diff) * 3)))
    pick = None if abs(diff) < 0.05 else ("a" if diff > 0 else "b")
    return {
        "pick": pick,
        "conf": round(conf, 2),
        "heard": "".join(phones),
        "raw": " ".join(raw),
        "method": method,
        "a": ipa_of(g2p_text(a)[1]),
        "b": ipa_of(g2p_text(b)[1]),
    }


# =====================================================================
# 5. Web-Server
# =====================================================================
def make_app(args):
    from fastapi import FastAPI, File, Form, HTTPException, UploadFile
    from fastapi.responses import RedirectResponse
    from fastapi.staticfiles import StaticFiles

    # Keine CORS-Freigabe: Browser erreichen den Dienst nur über das Backend (Login, Größenlimit).
    app = FastAPI(title="Spanisch-Aussprache")

    def need_model():
        if STATE["status"] != "bereit":
            raise HTTPException(
                503,
                "Das Lautmodell lädt noch." if STATE["status"] == "lädt" else f"Lautmodell-Fehler: {STATE['error']}",
            )

    async def audio_of(f):
        try:
            return read_wav(await f.read())
        except ValueError as ex:
            raise HTTPException(422, str(ex)) from ex

    @app.get("/api/health")
    def health():
        return {
            "ok": True,
            "phon": STATE["status"],
            "model": MODEL_ID,
            "device": STATE["device"],
            "stt": not args.no_stt and STATE["stt_status"] != "fehlt",
        }

    @app.post("/api/assess")
    async def assess(text: str = Form(...), audio: UploadFile = File(...)):
        need_model()
        a = await audio_of(audio)
        if len(text) > 240:
            raise HTTPException(422, "Bitte höchstens ein bis zwei Sätze.")
        with STATE["lock"]:
            return run_assess(text, a)

    @app.post("/api/pair")
    async def pair(a: str = Form(...), b: str = Form(...), audio: UploadFile = File(...)):
        need_model()
        x = await audio_of(audio)
        with STATE["lock"]:
            return run_pair(a, b, x)

    @app.post("/api/stt")
    async def stt(audio: UploadFile = File(...)):
        if args.no_stt:
            raise HTTPException(501, "Freie Spracherkennung ist abgeschaltet.")
        x = await audio_of(audio)
        with STATE["lock"]:
            model = get_stt(args.whisper)
            if model is None:
                raise HTTPException(501, "faster-whisper ist nicht installiert (pip install faster-whisper).")
            segs, _ = model.transcribe(x, language="es", beam_size=5, vad_filter=True)
            return {"text": " ".join(s.text.strip() for s in segs).strip()}

    @app.get("/")
    def root():
        return RedirectResponse("/spanisch-app.html")

    app.mount("/", StaticFiles(directory=APP_DIR), name="app")
    return app


def main():
    ap = argparse.ArgumentParser(description="Aussprache-Server für die Spanisch-App")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--cpu", action="store_true", help="GPU nicht benutzen")
    ap.add_argument("--no-stt", action="store_true", help="keine freie Spracherkennung (faster-whisper)")
    ap.add_argument("--whisper", default="small", help="Whisper-Größe für /api/stt (tiny, base, small, medium)")
    ap.add_argument("--ssl-cert")
    ap.add_argument("--ssl-key")
    ap.add_argument("--test", nargs=2, metavar=("WAV", "SATZ"), help="eine Aufnahme direkt prüfen")
    ap.add_argument("--g2p", metavar="SATZ", help="erwartete Lautschrift anzeigen")
    args = ap.parse_args()
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:  # noqa: BLE001, S110 (Konsole ohne reconfigure: Ausgabe bleibt wie sie ist)
            pass

    if args.g2p:
        words, expected = g2p_text(args.g2p)
        print(ipa_of(expected))
        for w in words:
            print(f"  {w['w']:<12} " + " ".join(f"{s['show']}→{s['ph'] or '∅'}" for s in w["segs"]))
        return

    try:
        import torch

        STATE["device"] = "cuda" if torch.cuda.is_available() and not args.cpu else "cpu"
    except ImportError:
        sys.exit("PyTorch fehlt: pip install torch (siehe Kopf dieser Datei).")

    if args.test:
        load_model(STATE["device"])
        if STATE["status"] != "bereit":
            sys.exit(1)
        with open(args.test[0], "rb") as f:
            res = run_assess(args.test[1], read_wav(f.read()))
        print(
            f"\nErwartet: [{res['expected']}]\nGehört:   [{res['heard']}]   (Modell: {res['raw']})\nPunkte:   {res['score']} / 100\n"
        )
        for w in res["words"]:
            mark = {"g": "🟢", "y": "🟡", "r": "🔴"}[w["status"]]
            detail = " ".join(
                f"{s['g']}" if s["ok"] else f"[{s['g']}: {s['exp']}→{s['got'] or '–'}]" for s in w["segs"] if s["g"]
            )
            print(f"  {mark} {w['w']:<12} {detail}")
        if res["issues"]:
            print("\nBaustellen:", ", ".join(f"{i['id']} in „{i['word']}“" for i in res["issues"]))
        return

    import uvicorn

    threading.Thread(target=load_model, args=(STATE["device"],), daemon=True).start()
    scheme = "https" if args.ssl_cert else "http"
    local = args.host in ("127.0.0.1", "0.0.0.0")  # noqa: S104 (nur Anzeige)
    print(f"🎧 Spanisch-App: {scheme}://{'localhost' if local else args.host}:{args.port}", flush=True)
    uvicorn.run(
        make_app(args),
        host=args.host,
        port=args.port,
        ssl_certfile=args.ssl_cert,
        ssl_keyfile=args.ssl_key,
        log_level="warning",
    )


if __name__ == "__main__":
    main()
