"""Vorausrechnung Tag für Tag: Konto, Schulden und Erspartes."""
import calendar
import datetime as dt
from collections import defaultdict

from .daten import NEUTRAL, SPAREN, TILGUNG

TAG = dt.timedelta(days=1)


def monatsende(d: dt.date) -> int:
    return calendar.monthrange(d.year, d.month)[1]


def aktiv(b: dict, d: dt.date) -> bool:
    """Fällt die regelmäßige Buchung auf diesen Tag? Tag 31 heißt: letzter Tag des Monats."""
    return (d.day == min(b["tag"], monatsende(d)) and d.month in b["monate"]
            and (not b["ab"] or d >= b["ab"]) and (not b["bis"] or d <= b["bis"]))


def _fluesse(k, d, leben, reise):
    weg = reise and reise["von"] <= d <= reise["bis"]
    out = []
    if leben and not weg and not any(z["ohne_leben"] and z["von"] <= d <= z["bis"] for z in k.zeitraeume):
        out.append((d, "Leben", -leben, "leben"))
    if reise and d == reise["buchen"]:
        out.append((d, f"Buchung {reise['name']}", -(reise["anreise"] + reise["extras"]), "reise"))
    if weg:
        out.append((d, f"Reise {reise['name']}", -reise["pro_tag"], "reise"))
    out += [(d, b["name"], b["betrag"], "einnahme" if b["betrag"] > 0 else "fix") for b in k.buchungen if aktiv(b, d)]
    out += [(d, e["name"], e["betrag"], "einnahme" if e["betrag"] > 0 else "ausgabe") for e in k.einmalig if e["datum"] == d]
    return out


def rechne(k, leben=None, reise=None):
    """Gibt (buchungen, stand) zurück; stand[datum] = (konto, schuld, erspartes) am Tagesende.

    Am Rate-Tag geht alles, was bis zur nächsten Rate nicht gebraucht wird, erst in die Schuld und dann ins Ersparte.
    """
    leben = k.leben if leben is None else leben
    ende = dt.date(k.jahre[1], 12, 31)
    # einen Monat weiter planen, damit die letzte Rate auch weiß, was danach kommt
    tage, d = {}, k.start
    while d <= ende + 45 * TAG:
        tage[d] = _fluesse(k, d, leben, reise)
        d += TAG
    konto, spar, schuld = k.konto, k.erspartes, k.schuld["offen"] if k.schuld else 0.0
    out, stand, d = [], {}, k.start
    while d <= ende:
        heute = list(tage[d])
        konto += sum(x[2] for x in heute)
        if k.schuld and schuld > 0 and d.day == k.schuld["zins_tag"] and d > k.start:
            schuld += schuld * k.schuld["zins"] / 12
        rate = 0.0
        if d in k.raten:
            rate = k.raten[d]
        elif d.day == k.rate_tag and (not k.rate_ab or d >= k.rate_ab):
            tief = lauf = 0.0
            t = d + TAG
            while t.day != k.rate_tag:
                lauf += sum(x[2] for x in tage[t])
                tief = min(tief, lauf)
                t += TAG
            rate = (konto + tief - k.puffer) // 10 * 10
        if rate > 0:
            an_schuld = min(rate, schuld)
            if an_schuld > 0:
                schuld -= an_schuld
                konto -= an_schuld
                heute.append((d, f"{k.schuld['name']} abbezahlt", -an_schuld, TILGUNG))
            if rate - an_schuld > 0:
                spar += rate - an_schuld
                konto -= rate - an_schuld
                heute.append((d, "gespart", -(rate - an_schuld), SPAREN))
        bedarf = max(-rate, -konto)
        if bedarf > 0 and spar > 0:
            holen = min(spar, bedarf)
            spar -= holen
            konto += holen
            heute.append((d, "vom Ersparten geholt", holen, NEUTRAL))
        out += heute
        stand[d] = (konto, schuld, spar)
        d += TAG
    return out, stand


def schuldenfrei(stand):
    return next((d for d in sorted(stand) if stand[d][1] < 0.5), None)


def summen(buchungen) -> dict:
    s = defaultdict(float)
    for _, _, b, kat in buchungen:
        if kat == NEUTRAL:
            continue
        if kat in (TILGUNG, SPAREN):
            s[kat] -= b
        else:
            s["ein" if b > 0 else "aus"] += b
    return s


def rueckwaerts(k, echt) -> dict:
    """Kontostand am Ende jedes Tages vor dem Planstart, aus den echten Umsätzen zurückgerechnet."""
    if not echt:
        return {}
    je_tag = defaultdict(float)
    for d, _, b, _ in echt:
        je_tag[d] += b
    out, konto, d = {}, k.konto, k.start - TAG
    while d >= min(je_tag):
        out[d] = konto
        konto -= je_tag[d]
        d -= TAG
    return out


def standardmonate(k) -> list:
    """Regelmäßige Einnahmen/Fixkosten je Monat, gleiche Monate zusammengefasst: [(von, bis, ein, fix)]"""
    out = []
    m = k.start.replace(day=1) if k.start.day == 1 else (k.start.replace(day=1) + 32 * TAG).replace(day=1)
    while m.year <= k.jahre[1]:
        tage = [m + i * TAG for i in range(monatsende(m))]
        betraege = [b["betrag"] for d in tage for b in k.buchungen if aktiv(b, d)]
        ein, fix = round(sum(x for x in betraege if x > 0), 2), round(sum(x for x in betraege if x < 0), 2)
        if out and out[-1][2:] == (ein, fix):
            out[-1] = (out[-1][0], m, ein, fix)
        else:
            out.append((m, m, ein, fix))
        m = (m + 32 * TAG).replace(day=1)
    return out
