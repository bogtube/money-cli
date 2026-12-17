"""Umsätze: Bank-CSV einlesen, ohne Doppelte ablegen, kategorisieren."""
import csv
import datetime as dt
import io
import os
import re
from collections import Counter
from pathlib import Path

from .config import Fehler

# Spezial-Kategorien: zählen nicht als normale Ausgabe/Einnahme
NEUTRAL, TILGUNG, SPAREN = "neutral", "tilgung", "sparen"
SPALTEN = {
    "datum": ("booking date", "buchungsdatum", "buchungstag", "datum", "date", "valuta", "wertstellung", "value date"),
    "betrag": ("amount (eur)", "betrag (eur)", "betrag (€)", "umsatz in eur", "betrag", "amount", "umsatz"),
    "name": ("partner name", "name zahlungsbeteiligter", "beguenstigter/zahlungspflichtiger", "begünstigter/zahlungspflichtiger",
             "zahlungsempfänger*in", "auftraggeber / begünstigter", "empfänger", "payee", "partner", "name"),
    "zweck": ("payment reference", "verwendungszweck", "buchungstext", "reference", "beschreibung", "description"),
}


def zahl(s: str) -> float:
    s = re.sub(r"[€\s\u00a0]|EUR", "", s or "").replace("−", "-")
    if re.search(r",\d{1,2}$", s):
        s = s.replace(".", "").replace(",", ".")
    return float(s.replace(",", ""))


def datum(s: str) -> dt.date:
    for f in ("%Y-%m-%d", "%d.%m.%Y", "%d.%m.%y", "%d/%m/%Y"):
        try:
            return dt.datetime.strptime(s.strip(), f).date()
        except ValueError:
            pass
    raise ValueError(f"Datum nicht lesbar: {s}")


def lies_bank_csv(roh: bytes) -> tuple[list, int]:
    """Liefert ([(datum, name, betrag, zweck)], Anzahl übersprungener Zeilen)."""
    try:
        text = roh.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = roh.decode("cp1252", errors="replace")
    zeilen = text.splitlines(keepends=True)
    # Manche Banken schreiben Kontodaten vor die Kopfzeile: erste Zeile mit Datum + Betrag suchen
    for start, z in enumerate(zeilen[:40]):
        for tz in (";", ",", "\t"):
            kopf = [h.strip().strip('"').lower() for h in next(csv.reader([z], delimiter=tz), [])]
            idx = {k: next((kopf.index(n) for n in namen if n in kopf), None) for k, namen in SPALTEN.items()}
            if idx["datum"] is not None and idx["betrag"] is not None:
                return _zeilen("".join(zeilen[start + 1:]), tz, idx)
    raise Fehler("Spalten nicht erkannt: Die CSV braucht eine Kopfzeile mit Datum und Betrag.")


def _zeilen(text, tz, idx):
    out, weg = [], 0
    for r in csv.reader(io.StringIO(text), delimiter=tz):
        if not any(x.strip() for x in r):
            continue
        feld = lambda k: r[idx[k]].strip() if idx[k] is not None and idx[k] < len(r) else ""  # noqa: E731
        try:
            out.append((datum(feld("datum")), feld("name") or "?", zahl(feld("betrag")), feld("zweck")))
        except ValueError:
            weg += 1
    return out, weg


def lade_umsaetze(pfad: Path) -> list:
    if not pfad.exists():
        return []
    with pfad.open(encoding="utf-8", newline="") as f:
        return [(dt.date.fromisoformat(r["datum"]), r["name"], float(r["betrag"]), r["zweck"]) for r in csv.DictReader(f)]


def importiere(roh: bytes, pfad: Path) -> dict:
    """Neue Umsätze anhängen. Gleiche Buchungen am selben Tag bleiben erhalten, ein erneuter Import verdoppelt nichts."""
    neu, weg = lies_bank_csv(roh)
    alt = lade_umsaetze(pfad)
    da, dazu = Counter(alt), []
    for u in neu:
        if da[u]:
            da[u] -= 1
        else:
            dazu.append(u)
    pfad.parent.mkdir(parents=True, exist_ok=True)
    tmp = pfad.with_suffix(".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["datum", "name", "betrag", "zweck"])
        for d, n, b, z in sorted(alt + dazu, key=lambda x: x[0]):
            w.writerow([d.isoformat(), n, f"{b:.2f}", z])
    os.replace(tmp, pfad)
    return {"neu": len(dazu), "bekannt": len(neu) - len(dazu), "uebersprungen": weg,
            "von": min((u[0] for u in neu), default=None), "bis": max((u[0] for u in neu), default=None)}


def kategorie(name: str, zweck: str, betrag: float, regeln: list) -> str:
    for rx, kat in regeln:
        if rx.search(f"{name} {zweck}"):
            return kat
    return "einnahme" if betrag > 0 else "ausgabe"


def buchungen(umsaetze: list, regeln: list) -> list:
    """(datum, name, betrag, kategorie)"""
    return [(d, n, b, kategorie(n, z, b, regeln)) for d, n, b, z in umsaetze]
