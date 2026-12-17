"""Konfiguration (TOML) lesen und prüfen."""
import datetime as dt
import os
import re
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

ARTEN = ("pause", "lernen", "arbeit", "reise", "frei")


class Fehler(Exception):
    """Verständliche Meldung für den Nutzer."""


def konfig_pfad() -> Path:
    if os.getenv("MONEY_CONFIG"):
        return Path(os.environ["MONEY_CONFIG"]).expanduser()
    basis = os.getenv("XDG_CONFIG_HOME") or "~/.config"
    return Path(basis).expanduser() / "money-cli" / "config.toml"


def daten_pfad() -> Path:
    if os.getenv("MONEY_DATA"):
        return Path(os.environ["MONEY_DATA"]).expanduser()
    basis = os.getenv("XDG_DATA_HOME") or "~/.local/share"
    return Path(basis).expanduser() / "money-cli" / "umsaetze.csv"


@dataclass
class Konfig:
    jahre: tuple
    start: dt.date
    konto: float
    erspartes: float
    leben: float
    waehrung: str = "€"
    puffer: float = 100.0
    rate_tag: int = 8
    rate_ab: dt.date | None = None
    schuld: dict | None = None
    schuld_staende: dict = field(default_factory=dict)
    buchungen: list = field(default_factory=list)
    einmalig: list = field(default_factory=list)
    raten: dict = field(default_factory=dict)
    zeitraeume: list = field(default_factory=list)
    termine: list = field(default_factory=list)
    reisen: list = field(default_factory=list)
    regeln: list = field(default_factory=list)


def _zahl(d, key, wo, standard=None):
    v = d.get(key, standard)
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise Fehler(f"{wo}: '{key}' muss eine Zahl sein.")
    return float(v)


def _datum(d, key, wo, pflicht=True):
    v = d.get(key)
    if v is None and not pflicht:
        return None
    if isinstance(v, dt.datetime) or not isinstance(v, dt.date):
        raise Fehler(f"{wo}: '{key}' muss ein Datum sein, z. B. {key} = 2027-03-01 (ohne Anführungszeichen).")
    return v


def _text(d, key, wo, standard=None):
    v = d.get(key, standard)
    if not isinstance(v, str) or not v:
        raise Fehler(f"{wo}: '{key}' fehlt oder ist kein Text.")
    return v


def lade(pfad: Path) -> Konfig:
    try:
        roh = tomllib.loads(pfad.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise Fehler(f"Keine Konfiguration gefunden ({pfad}).\n"
                     "Anlegen mit:  money init      Erst ausprobieren:  money --demo") from None
    except tomllib.TOMLDecodeError as e:
        raise Fehler(f"{pfad} ist kein gültiges TOML: {e}") from None
    return aus_dict(roh)


def aus_dict(roh: dict) -> Konfig:
    s = roh.get("start")
    if not isinstance(s, dict):
        raise Fehler("Abschnitt [start] fehlt.")
    start = _datum(s, "datum", "[start]")
    allg = roh.get("allgemein", {})
    jahre = allg.get("jahre", [start.year, start.year + 1])
    if len(jahre) != 2 or not all(isinstance(j, int) for j in jahre) or jahre[0] >= jahre[1]:
        raise Fehler("[allgemein]: 'jahre' braucht zwei Jahre, z. B. [2026, 2027].")
    if start > dt.date(jahre[1], 12, 31):
        raise Fehler("[start]: 'datum' liegt hinter dem letzten angezeigten Jahr.")
    k = Konfig(jahre=tuple(jahre), start=start, konto=_zahl(s, "konto", "[start]"),
               erspartes=_zahl(s, "erspartes", "[start]", 0.0),
               leben=_zahl(roh.get("leben", {}), "pro_tag", "[leben]", 0.0),
               waehrung=allg.get("waehrung", "€"))
    sp = roh.get("sparen", {})
    k.puffer = _zahl(sp, "puffer", "[sparen]", 100.0)
    k.rate_tag = int(_zahl(sp, "tag", "[sparen]", 8))
    if not 1 <= k.rate_tag <= 28:
        raise Fehler("[sparen]: 'tag' muss zwischen 1 und 28 liegen.")
    k.rate_ab = _datum(sp, "ab", "[sparen]", pflicht=False)

    if "schuld" in roh:
        x = roh["schuld"]
        k.schuld = {"name": x.get("name", "Schulden"), "offen": _zahl(x, "offen", "[schuld]"),
                    "zins": _zahl(x, "zins_prozent", "[schuld]", 0.0) / 100,
                    "zins_tag": int(_zahl(x, "zins_tag", "[schuld]", 1))}
        for monat, betrag in x.get("staende", {}).items():
            if not re.fullmatch(r"\d{4}-\d{2}", monat):
                raise Fehler(f"[schuld.staende]: '{monat}' bitte als \"JJJJ-MM\" schreiben.")
            k.schuld_staende[(int(monat[:4]), int(monat[5:]))] = float(betrag)

    for i, x in enumerate(roh.get("buchung", []), 1):
        wo = f"[[buchung]] Nr. {i}"
        tag = x.get("tag")
        if tag == "ende":
            tag = 31
        if isinstance(tag, bool) or not isinstance(tag, int) or not 1 <= tag <= 31:
            raise Fehler(f"{wo}: 'tag' muss 1 bis 31 oder \"ende\" sein.")
        monate = x.get("monate", list(range(1, 13)))
        k.buchungen.append({"name": _text(x, "name", wo), "betrag": _zahl(x, "betrag", wo), "tag": tag, "monate": set(monate),
                            "ab": _datum(x, "ab", wo, False), "bis": _datum(x, "bis", wo, False)})
    for i, x in enumerate(roh.get("einmalig", []), 1):
        wo = f"[[einmalig]] Nr. {i}"
        k.einmalig.append({"name": _text(x, "name", wo), "betrag": _zahl(x, "betrag", wo), "datum": _datum(x, "datum", wo)})
    for i, x in enumerate(roh.get("rate", []), 1):
        wo = f"[[rate]] Nr. {i}"
        k.raten[_datum(x, "datum", wo)] = _zahl(x, "betrag", wo)
    for i, x in enumerate(roh.get("zeitraum", []), 1):
        wo = f"[[zeitraum]] Nr. {i}"
        if x.get("art") not in ARTEN:
            raise Fehler(f"{wo}: 'art' muss eines davon sein: {', '.join(ARTEN)}.")
        z = {"name": _text(x, "name", wo), "art": x["art"], "von": _datum(x, "von", wo), "bis": _datum(x, "bis", wo),
             "werktags": bool(x.get("werktags", False)), "ohne_leben": bool(x.get("ohne_leben", False))}
        if z["bis"] < z["von"]:
            raise Fehler(f"{wo}: 'bis' liegt vor 'von'.")
        k.zeitraeume.append(z)
    for i, x in enumerate(roh.get("termin", []), 1):
        wo = f"[[termin]] Nr. {i}"
        k.termine.append({"name": _text(x, "name", wo), "datum": _datum(x, "datum", wo), "wichtig": bool(x.get("wichtig", False))})
    for i, x in enumerate(roh.get("reise", []), 1):
        wo = f"[[reise]] Nr. {i}"
        r = {"name": _text(x, "name", wo), "von": _datum(x, "von", wo), "bis": _datum(x, "bis", wo),
             "anreise": _zahl(x, "anreise", wo, 0.0), "pro_tag": _zahl(x, "pro_tag", wo, 0.0), "extras": _zahl(x, "extras", wo, 0.0),
             "buchen": _datum(x, "buchen", wo, False), "route": x.get("route", "")}
        if r["bis"] < r["von"]:
            raise Fehler(f"{wo}: 'bis' liegt vor 'von'.")
        r["buchen"] = r["buchen"] or r["von"]
        k.reisen.append(r)
    for i, x in enumerate(roh.get("regel", []), 1):
        wo = f"[[regel]] Nr. {i}"
        try:
            k.regeln.append((re.compile(_text(x, "muster", wo), re.I), _text(x, "kategorie", wo)))
        except re.error as e:
            raise Fehler(f"{wo}: Muster ungültig ({e}).") from None
    return k
