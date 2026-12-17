"""Alle Ansichten. Jede Funktion liefert eine Liste fertiger Zeilen mit ANSI-Farben."""
import calendar
import datetime as dt
import re
from collections import defaultdict

from . import plan
from .daten import NEUTRAL, SPAREN, TILGUNG

MONATE = "Januar Februar März April Mai Juni Juli August September Oktober November Dezember".split()
TAGE = "Mo Di Mi Do Fr Sa So".split()
GRUEN, ROT, GELB, TUERKIS, LILA, GRAU, FETT = "92", "91", "93", "96", "95", "90", "1;97"
# Art -> (Terminalfarbe, Emoji, Name)
ART = {
    "termin": ("1;97;48;5;129", "🎯", "wichtiger Termin"), "pause": ("30;48;5;213", "🟪", "Pause"),
    "ein": ("1;30;48;5;77", "🟩", "Geld kommt"), "reise": ("1;30;48;5;51", "🟫", "Reise"),
    "lernen": ("30;48;5;227", "🟨", "Lernen"), "viel": ("1;97;48;5;160", "🟥", "über 50 weg"),
    "frei": ("30;48;5;151", "🟩", "freie Zeit"), "arbeit": ("97;48;5;25", "🟦", "Arbeit"),
    "wenig": ("30;48;5;215", "🟧", "bis 50 weg"), "": ("90", "⬛", "nichts"),
}
RUHIG = ("wenig", "", "arbeit")


def farbe(code, text):
    return f"\033[{code}m{text}\033[0m"


def ohne_farbe(text):
    return re.sub(r"\033\[[0-9;]*m", "", text)


def laenge(text):
    return len(ohne_farbe(text))


def reihe(bloecke, luecke=2):
    """Blöcke (Zeilenlisten) nebeneinander, bündig trotz Farbcodes."""
    breiten = [max((laenge(z) for z in b), default=0) for b in bloecke]
    out = []
    for i in range(max(len(b) for b in bloecke)):
        zeile = [b[i] if i < len(b) else "" for b in bloecke]
        out.append((" " * luecke).join(z + " " * (w - laenge(z)) for z, w in zip(zeile, breiten)).rstrip())
    return out


def fliessen(bloecke, breite, luecke=4):
    """So viele Blöcke pro Reihe, wie passen."""
    w = max(laenge(z) for b in bloecke for z in b)
    n = max(1, (breite + luecke) // (w + luecke))
    out = []
    for i in range(0, len(bloecke), n):
        out += reihe([b + [" " * w] for b in bloecke[i:i + n]], luecke)
    return out


class Ansicht:
    def __init__(self, k, echt, heute=None):
        self.k = k
        self.heute = heute or dt.date.today()
        echt = [x for x in echt if x[0] < k.start]
        geplant, self.stand = plan.rechne(k)
        self.b = sorted(echt + geplant, key=lambda x: x[0])
        self.frueher = plan.rueckwaerts(k, echt)
        self.je_monat, self.je_tag = defaultdict(list), defaultdict(lambda: [0.0, 0.0])
        for x in self.b:
            self.je_monat[(x[0].year, x[0].month)].append(x)
            if x[3] not in (NEUTRAL, TILGUNG, SPAREN):
                self.je_tag[x[0]][x[2] < 0] += x[2]

    # ---------------------------------------------------------------- Bausteine
    def geld(self, v, vz=False):
        return f"{v:{'+' if vz else ''}.0f} {self.k.waehrung}"

    def art(self, d):
        ein, aus = self.je_tag[d] if d in self.je_tag else (0.0, 0.0)
        if any(t["wichtig"] and t["datum"] == d for t in self.k.termine):
            return "termin"
        arten = {z["art"] for z in self.k.zeitraeume if z["von"] <= d <= z["bis"] and not (z["werktags"] and d.weekday() > 4)}
        if any(r["von"] <= d <= r["bis"] for r in self.k.reisen):
            arten.add("reise")
        if "pause" in arten:
            return "pause"
        if ein >= 50:
            return "ein"
        for a in ("reise", "lernen"):
            if a in arten:
                return a
        if aus < -50:
            return "viel"
        for a in ("frei", "arbeit"):
            if a in arten:
                return a
        return "wenig" if aus <= -0.5 else ""

    def summe(self, j, m):
        return plan.summen(self.je_monat.get((j, m), []))

    def stand_text(self, j, m):
        """Eine Zeile: offene Schuld oder Erspartes am Monatsende."""
        lz = dt.date(j, m, calendar.monthrange(j, m)[1])
        if lz in self.stand:
            _, schuld, spar = self.stand[lz]
            if schuld >= 0.5:
                return LILA, f"{self.k.schuld['name']} offen {self.geld(schuld)}"
            return TUERKIS, f"Erspartes {self.geld(spar)}"
        if (j, m) in self.k.schuld_staende:
            return LILA, f"{self.k.schuld['name']} offen {self.geld(self.k.schuld_staende[(j, m)])}"
        return GRAU, ""

    def legende(self, arten=None, emoji=False):
        da = {self.art(dt.date(j, 1, 1) + dt.timedelta(days=i)) for j in self.k.jahre for i in range(366)}
        return [(e if emoji else farbe(c, " 12 ")) + " " + n for a, (c, e, n) in ART.items()
                if a in da and (arten is None or a in arten)]

    # ---------------------------------------------------------------- Kalender
    def monatsblock(self, j, m):
        s = self.summe(j, m)
        name = MONATE[m - 1]
        z = [farbe(FETT, f"━ {name} " + "━" * (33 - len(name))), farbe(GRAU, "KW  " + "".join(f"{t:>4}" for t in TAGE) + "    ")]
        for w in calendar.Calendar().monthdatescalendar(j, m):
            zeile = farbe(GRAU, f"{w[0].isocalendar()[1]:>2}  ")
            for d in w:
                if d.month != m:
                    zeile += "    "
                    continue
                a = self.art(d)
                c = "1;30;107" if d == self.heute else "37" if a in RUHIG else ART[a][0]
                zeile += " " + farbe(c, f"{d.day:>2} ")
            z.append(zeile + "    ")
        z += [" " * 36] * (8 - len(z))
        ein, aus, rest = f"Ein {s['ein']:.0f}", f"Aus {-s['aus']:.0f}", f"Rest {s['ein'] + s['aus']:+.0f}"
        c, text = self.stand_text(j, m)
        return z + [farbe(GRUEN, f"{ein:<11}") + farbe(ROT, f"{aus:<11}") + farbe(FETT, f"{rest:<14}"), farbe(c, f"{text[:36]:<36}")]

    def neben(self, breite):
        """Beide Jahre nebeneinander; Zahlen rechts daneben, wenn Platz ist, sonst darunter."""
        def jahr_breite(n):
            return n * 36 + (n - 1) * 2

        def gesamt(n):
            return 2 * jahr_breite(n) + 5
        tafeln = [self.vergleich()] + self.stats()
        rechts = max(laenge(z) for t in tafeln for z in t)
        seite = next((n for n in (4, 3, 2) if gesamt(n) + 4 + rechts <= breite), None)
        n = seite or max([x for x in (1, 2, 3, 4) if gesamt(x) <= breite] or [1])
        jb = jahr_breite(n)
        out = [farbe(FETT, f"{self.titel(self.k.jahre[0]):^{jb}}") + "     " + farbe(FETT, f"{self.titel(self.k.jahre[1]):^{jb}}")]
        for q in range(1, 13, n):
            links, re_ = (reihe([self.monatsblock(j, m) for m in range(q, min(q + n, 13))]) for j in self.k.jahre)
            out += [""] + [x + " " * (jb - laenge(x)) + farbe(GRAU, "  │  ") + y for x, y in zip(links, re_)]
        out += [""] + fliessen([[x] for x in self.legende([a for a in ART if a not in RUHIG])], min(breite, 2 * jb), 2)
        if seite:
            return reihe([out, [z for t in tafeln for z in t + [""]]], 4)
        return out + [""] + fliessen(tafeln, breite)

    def titel(self, j):
        if self.k.start <= dt.date(j, 1, 1):
            return f"{j} (Plan)"
        return f"{j} (echt)" if self.k.start > dt.date(j, 12, 31) else f"{j} (Plan ab {self.k.start:%d.%m.})"

    def streifen(self):
        out = []
        for j in self.k.jahre:
            out += [str(j)]
            for m in range(1, 13):
                z = ""
                for t in range(1, calendar.monthrange(j, m)[1] + 1):
                    d = dt.date(j, m, t)
                    z += ("│" if d.weekday() == 0 and t > 1 else "") + ART[self.art(d)][1]
                out.append(f"{MONATE[m - 1][:3]} {z}")
            out.append("")
        return out + ["  ".join(self.legende(emoji=True))]

    def monat(self, j, m, alles=False):
        """Ein Monat mit Einnahmen und Ausgaben an jedem Tag."""
        name = MONATE[m - 1]
        out = [farbe(FETT, f"━━ {name} {j} " + "━" * (66 - len(name))), farbe(GRAU, "KW  " + "".join(f"{t:>8}" for t in TAGE) + "     Woche")]
        for w in calendar.Calendar().monthdatescalendar(j, m):
            z1, z2, z3, se, sa = farbe(GRAU, f"{w[0].isocalendar()[1]:>2}  "), "    ", "    ", 0.0, 0.0
            for d in w:
                if d.month != m:
                    z1, z2, z3 = z1 + " " * 8, z2 + " " * 8, z3 + " " * 8
                    continue
                ein, aus = self.je_tag[d] if d in self.je_tag else (0.0, 0.0)
                se, sa, a = se + ein, sa + aus, self.art(d)
                c = "1;30;107" if d == self.heute else "97" if a in ("viel", "ein", "wenig", "") else ART[a][0]
                z1 += " " * 5 + farbe(c, f"{d.day:>2} ")
                z2 += farbe(GRUEN, f"{ein:>+8.0f}") if ein >= 0.5 else " " * 8
                z3 += farbe(ROT, f"{aus:>8.0f}") if aus <= -0.5 else farbe(GRAU, f"{'·':>8}")
            out += [z1, z2 + farbe(GRUEN, f"{se:>+10.0f}"), z3 + farbe(ROT, f"{sa:>10.0f}")]
        s = self.summe(j, m)
        teile = [farbe(GRUEN, f"Ein {self.geld(s['ein'])}"), farbe(ROT, f"Aus {self.geld(-s['aus'])}"),
                 farbe(FETT, f"Rest {self.geld(s['ein'] + s['aus'], True)}")]
        if s[TILGUNG] > 0.5:
            teile.append(farbe(LILA, f"getilgt {self.geld(s[TILGUNG])}"))
        if s[SPAREN] > 0.5:
            teile.append(farbe(TUERKIS, f"gespart {self.geld(s[SPAREN])}"))
        out.append("    " + "  ".join(teile))
        lz = dt.date(j, m, calendar.monthrange(j, m)[1])
        konto = self.stand[lz][0] if lz in self.stand else self.frueher.get(lz)
        c, text = self.stand_text(j, m)
        ende = ([farbe(FETT, f"Konto {self.geld(konto)}")] if konto is not None else []) + ([farbe(c, text)] if text else [])
        if ende:
            out.append("    Monatsende: " + "  ".join(ende))
        ev = [(t["datum"], t["name"]) for t in self.k.termine]
        ev += [(z["von"], f"{z['name']} bis {z['bis']:%d.%m.}") for z in self.k.zeitraeume]
        ev += [(r["von"], f"Reise {i}: {r['name']} bis {r['bis']:%d.%m.}") for i, r in enumerate(self.k.reisen, 1)]
        out += ["    " + farbe(GELB, f"{d:%d.%m.}  {t}") for d, t in sorted(ev) if (d.year, d.month) == (j, m)]
        if alles:
            for d, n, b, kat in self.je_monat.get((j, m), []):
                out.append(f"    {farbe(GRAU, f'{d:%d.%m.}')}  {farbe(GRUEN if b > 0 else ROT, f'{b:>10.2f}')}  {n[:34]:<34} {farbe(GRAU, kat)}")
        return out

    # ---------------------------------------------------------------- Zahlen
    def jahr(self, j):
        out = [farbe(FETT, f"━━ {self.titel(j)} " + "━" * (68 - len(self.titel(j)))),
               farbe(GRAU, f"{'Monat':<11}{'Ein':>8}{'Aus':>8}{'Rest':>8}{'Tilgung':>9}{'Gespart':>9}{'Konto':>9}{'Schuld':>9}")]
        ges = defaultdict(float)
        for m in range(1, 13):
            s = self.summe(j, m)
            for a, v in s.items():
                ges[a] += v
            lz = dt.date(j, m, calendar.monthrange(j, m)[1])
            if lz in self.stand:
                konto, schuld = f"{self.stand[lz][0]:.0f}", f"{self.stand[lz][1]:.0f}"
            else:
                konto = f"{self.frueher[lz]:.0f}" if lz in self.frueher else "–"
                schuld = f"{self.k.schuld_staende[(j, m)]:.0f}" if (j, m) in self.k.schuld_staende else "–"
            out.append(self._zeile(MONATE[m - 1], s) + f"{konto:>9}" + farbe(LILA, f"{schuld:>9}"))
        return out + [self._zeile("Summe", ges)]

    def _zeile(self, name, s):
        rest = s["ein"] + s["aus"]
        return (f"{name:<11}" + farbe(GRUEN, f"{s['ein']:>8.0f}") + farbe(ROT, f"{-s['aus']:>8.0f}")
                + farbe(GRUEN if rest >= 0 else ROT, f"{rest:>+8.0f}") + farbe(LILA, f"{s[TILGUNG]:>9.0f}") + farbe(TUERKIS, f"{s[SPAREN]:>9.0f}"))

    def vergleich(self):
        koepfe = "   ".join(f"{f'──────── {j} ────────':^25}" for j in self.k.jahre)
        out = [farbe(FETT, " " * 11 + koepfe), farbe(GRAU, f"{'Monat':<11}" + "   ".join([f"{'Ein':>8}{'Aus':>8}{'Rest':>9}"] * 2))]
        ges = {j: [0.0, 0.0] for j in self.k.jahre}

        def teil(ein, aus):
            rest = ein + aus
            return farbe(GRUEN, f"{ein:>8.0f}") + farbe(ROT, f"{-aus:>8.0f}") + farbe("1;92" if rest >= 0 else "1;91", f"{rest:>+9.0f}")
        for m in range(1, 13):
            zellen = []
            for j in self.k.jahre:
                s = self.summe(j, m)
                ges[j][0] += s["ein"]
                ges[j][1] += s["aus"]
                zellen.append(teil(s["ein"], s["aus"]))
            out.append(f"{MONATE[m - 1]:<11}" + "   ".join(zellen))
        return out + [f"{'Summe':<11}" + "   ".join(teil(*ges[j]) for j in self.k.jahre)]

    def stats(self):
        """Tafeln: Standardmonat, Schulden + Jahresende, Tagesbudget im Vergleich."""
        k, ende, tafeln = self.k, dt.date(self.k.jahre[1], 12, 31), []

        def zeile(text, c, wert):
            return f"  {text:<34}" + farbe(c, f"{wert:>10}")

        def kopf(text):
            return farbe(FETT, f"━━ {text} " + "━" * max(0, 43 - len(text)))
        for von, bis, ein, fix in plan.standardmonate(k)[-3:]:
            wann = f"{von:%m/%Y}" if von == bis else f"{von:%m/%Y}–{bis:%m/%Y}"
            frei, leben = ein + fix, k.leben * 30
            tafeln.append([kopf(f"Standardmonat {wann}"), zeile("Einnahmen", GRUEN, self.geld(ein)), zeile("Fixkosten", ROT, self.geld(fix)),
                           zeile(f"Leben ({k.leben:g} {k.waehrung} am Tag)", ROT, self.geld(-leben)),
                           zeile("übrig für Schulden / Sparen", "1;96", self.geld(frei - leben)),
                           zeile("pro Tag frei nach Fixkosten", "1;93", self.geld(frei / 30))])
        konto, schuld, spar = self.stand[ende]
        t = [kopf(f"Ende {ende.year}")]
        if k.schuld:
            getilgt = sum(-b for d, _, b, kat in self.b if kat == TILGUNG and d >= k.start)
            frei_ab = plan.schuldenfrei(self.stand)
            t += [zeile(f"{k.schuld['name']} offen am Start", ROT, self.geld(k.schuld["offen"])),
                  zeile("Zinsen obendrauf", ROT, self.geld(getilgt + schuld - k.schuld["offen"])),
                  zeile("schuldenfrei am", GRUEN if frei_ab else ROT, f"{frei_ab:%d.%m.%Y}" if frei_ab else "später")]
            if schuld >= 0.5:
                t.append(zeile("noch offen", ROT, self.geld(schuld)))
        tafeln.append(t + [zeile("Erspartes", "1;96", self.geld(spar)), zeile("Konto", FETT, self.geld(konto))])
        t = [kopf("Wenn du am Tag mehr oder weniger ausgibst"), farbe(GRAU, f"  {'pro Tag':<12}{'schuldenfrei' if k.schuld else '':>14}{'Ende ' + str(ende.year):>16}")]
        for wert in sorted({max(0, k.leben + x) for x in (-3, 0, 3, 8, 13)}):
            _, st = plan.rechne(k, leben=wert)
            frei_ab, netto, tief = plan.schuldenfrei(st), st[ende][2] - st[ende][1], min(v[0] for v in st.values())
            wann = (f"{frei_ab:%d.%m.%Y}" if frei_ab else "später") if k.schuld else ""
            t.append(f"  {f'{wert:g} {k.waehrung}':<12}{wann:>14}" + farbe(GRUEN if netto >= 0 else ROT, f"{self.geld(netto, True):>16}")
                     + (farbe(ROT, f"  Konto bis {self.geld(tief)}") if tief < -1 else ""))
        return tafeln + [t]

    def reisen(self):
        if not self.k.reisen:
            return ["Keine Reisen eingetragen. Füge [[reise]] in deine Konfiguration ein."]
        ende = dt.date(self.k.jahre[1], 12, 31)
        out = [farbe(FETT, "━━ Reisen " + "━" * 60), farbe(GRAU, "Nur zum Vergleich: Die Kosten stecken nicht im normalen Plan.")]
        for i, r in enumerate(self.k.reisen, 1):
            tage = (r["bis"] - r["von"]).days + 1
            kosten = r["anreise"] + r["extras"] + tage * r["pro_tag"]
            _, st = plan.rechne(self.k, reise=r)
            vorher, nachher = (s[ende][2] - s[ende][1] for s in (self.stand, st))
            out += ["", farbe("1;96", f"{i}  {r['name']}") + f"   {r['von']:%d.%m.}–{r['bis']:%d.%m.%Y} ({tage} Tage)"]
            if r["route"]:
                out.append(f"   {r['route']}")
            out += [f"   Anreise {r['anreise']:.0f} + {tage} × {r['pro_tag']:.0f} + Extras {r['extras']:.0f} = " + farbe("1;93", self.geld(kosten)),
                    f"   Ende {ende.year}: " + farbe(TUERKIS, self.geld(nachher)) + f" statt {self.geld(vorher)}, tiefster Kontostand {self.geld(min(v[0] for v in st.values()))}"]
        return out
