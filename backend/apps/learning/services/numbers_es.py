"""Spanische Zahlwörter und Ziffern ineinander umrechnen, damit „30 años“ und „treinta años“ gleich zählen."""

import re

_UNITS = "cero uno dos tres cuatro cinco seis siete ocho nueve diez once doce trece catorce quince".split()
_UNITS += ["dieciséis", "diecisiete", "dieciocho", "diecinueve", "veinte", "veintiuno", "veintidós", "veintitrés"]
_UNITS += ["veinticuatro", "veinticinco", "veintiséis", "veintisiete", "veintiocho", "veintinueve"]
_TENS = {30: "treinta", 40: "cuarenta", 50: "cincuenta", 60: "sesenta", 70: "setenta", 80: "ochenta", 90: "noventa"}
_HUNDREDS = {100: "ciento", 200: "doscientos", 300: "trescientos", 400: "cuatrocientos", 500: "quinientos"}
_HUNDREDS |= {600: "seiscientos", 700: "setecientos", 800: "ochocientos", 900: "novecientos"}

# un/uno/una bleiben draußen: meist Artikel
_VALUE = {w: k for k, w in enumerate(_UNITS) if k != 1} | {w: k for k, w in _TENS.items()}
_VALUE |= {w: k for k, w in _HUNDREDS.items()} | {w[:-2] + "as": k for k, w in _HUNDREDS.items() if k > 100}
_VALUE |= {"cien": 100, "mil": 1000, "veintiún": 21, "veintiuna": 21}
_ONE = {"un", "uno", "una"}


def to_words(n: int) -> str:
    """0 bis 999 als Wort; größere Zahlen bleiben Ziffern."""
    if n < len(_UNITS):
        return _UNITS[n]
    if n < 100:
        return _TENS[n // 10 * 10] + (f" y {_UNITS[n % 10]}" if n % 10 else "")
    if n < 1000:
        return "cien" if n == 100 else _HUNDREDS[n // 100 * 100] + (f" {to_words(n % 100)}" if n % 100 else "")
    return str(n)


def digits_to_words(text: str) -> str:
    return re.sub(r"\d+", lambda m: to_words(int(m[0])) if len(m[0]) <= 3 else m[0], text)


def words_to_digits(text: str) -> str:
    """Zahlwörter durch Ziffern ersetzen. Besteht der Text nur aus einer Zahl, bleibt er: dann ist das Wort gefragt."""
    toks = text.split()
    out: list[str] = []
    cur: int | None = None
    k = 0
    while k < len(toks):
        t, nxt = toks[k], toks[k + 1] if k + 1 < len(toks) else ""
        if cur is not None and t == "y" and cur % 100 in _TENS and (nxt in _ONE or 0 < _VALUE.get(nxt, 0) < 10):
            cur += _VALUE.get(nxt, 1)
            k += 1
        elif t in _VALUE:
            v = _VALUE[t]
            if v == 1000 and cur and cur < 1000:
                cur *= 1000
            elif cur and ((cur % 1000 == 0 and v < 1000) or (cur % 100 == 0 and v < 100)):
                cur += v
            else:
                if cur is not None:
                    out.append(str(cur))
                cur = v
        else:
            if cur is not None:
                out.append(str(cur))
                cur = None
            out.append(t)
        k += 1
    if cur is not None:
        out.append(str(cur))
    return text if len(out) == 1 else " ".join(out)
