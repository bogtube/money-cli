"""Erfundene Daten zum Ausprobieren. Ähnlichkeiten mit echten Personen sind Zufall."""
import calendar
import datetime as dt
import random

KONFIG = '''
[allgemein]
jahre = [2026, 2027]

[start]
datum = 2027-01-01
konto = 640.0
erspartes = 200.0

[leben]
pro_tag = 15

[sparen]
tag = 5
puffer = 150

[schuld]
name = "Kredit"
offen = 1800
zins_prozent = 12
[schuld.staende]
"2026-06" = 2600
"2026-09" = 2250
"2026-12" = 1800

[[buchung]]
name = "Nebenjob"
betrag = 980
tag = "ende"

[[buchung]]
name = "Unterstützung"
betrag = 350
tag = 1

[[buchung]]
name = "Miete"
betrag = -420
tag = 1

[[buchung]]
name = "Handy + Internet"
betrag = -35
tag = 12

[[buchung]]
name = "Versicherung"
betrag = -120
tag = 15
monate = [3, 9]

[[einmalig]]
name = "Neues Fahrrad"
betrag = -280
datum = 2027-04-20

[[zeitraum]]
name = "Lernphase"
art = "lernen"
von = 2027-01-18
bis = 2027-02-18

[[zeitraum]]
name = "Nebenjob"
art = "arbeit"
von = 2027-01-01
bis = 2027-12-31
werktags = true

[[zeitraum]]
name = "Bei der Familie"
art = "pause"
von = 2027-12-23
bis = 2027-12-31
ohne_leben = true

[[termin]]
name = "Prüfung Statistik"
datum = 2027-02-19
wichtig = true

[[reise]]
name = "Interrail"
von = 2027-08-09
bis = 2027-08-22
anreise = 290
pro_tag = 38
extras = 40
buchen = 2027-06-10
route = "Prag → Budapest → Ljubljana"

[[regel]]
muster = "kredit"
kategorie = "tilgung"
'''


def umsaetze() -> list:
    """Ein erfundenes Jahr 2026, bei jedem Aufruf gleich."""
    z, out = random.Random(7), []
    for m in range(1, 13):
        lz = calendar.monthrange(2026, m)[1]
        out += [(dt.date(2026, m, 1), "Miete", -420.0, ""), (dt.date(2026, m, 1), "Unterstützung", 350.0, ""),
                (dt.date(2026, m, 12), "Handy + Internet", -35.0, ""), (dt.date(2026, m, lz), "Café Beispiel", 780.0 + z.randint(0, 160), "Lohn"),
                (dt.date(2026, m, 5), "Kredit", -110.0, "Rate")]
        for t in range(1, lz + 1):
            if z.random() < 0.9:
                out.append((dt.date(2026, m, t), z.choice(["Supermarkt", "Bäckerei", "Mensa", "Kino", "Drogerie"]), -round(z.uniform(4, 46), 2), ""))
    return sorted(out, key=lambda x: x[0])
