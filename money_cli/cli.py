"""Kommandozeile."""
import argparse
import datetime as dt
import os
import re
import shutil
import subprocess
import sys
import tomllib
from importlib import resources
from pathlib import Path

from . import __version__, daten, demo
from .ansicht import Ansicht, fliessen, ohne_farbe
from .config import Fehler, aus_dict, daten_pfad, konfig_pfad, lade

HILFE = """Ansichten:
  (nichts)       beide Jahre nebeneinander, dazu alle Zahlen
  2027           ein Jahr Tag für Tag
  2027-03        ein Monat Tag für Tag   (-a zeigt jede Buchung)
  tage           beide Jahre Tag für Tag
  jahr           Monatsübersicht
  vergleich      nur die Zahlen beider Jahre
  stats          Standardmonat, Schulden, Jahresende
  streifen       ein Monat pro Zeile, mit Emojis
  reisen         Reisen mit Kosten

Einrichten:
  init           Konfiguration anlegen
  import DATEI   Bank-CSV einlesen
  pfade          zeigt, wo deine Dateien liegen"""


def parser():
    p = argparse.ArgumentParser(prog="money", description="Geldkalender fürs Terminal.", epilog=HILFE, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("ansicht", nargs="?", default="", help="siehe unten")
    p.add_argument("datei", nargs="?", help="CSV-Datei für import")
    p.add_argument("-a", "--alles", action="store_true", help="jede einzelne Buchung zeigen")
    p.add_argument("--demo", action="store_true", help="mit erfundenen Daten ausprobieren")
    p.add_argument("--breite", type=int, help="Breite von Hand, sonst automatisch")
    p.add_argument("--farbe", action="store_true", help="Farben auch beim Umleiten in eine Datei")
    p.add_argument("--version", action="version", version=__version__)
    return p


def init():
    ziel = konfig_pfad()
    if ziel.exists():
        raise Fehler(f"Es gibt schon eine Konfiguration: {ziel}")
    heute = dt.date.today()
    text = resources.files("money_cli").joinpath("vorlage.toml").read_text(encoding="utf-8")
    for a, b in (("{heute}", heute.isoformat()), ("{jahr1}", str(heute.year + 1)), ("{jahr}", str(heute.year))):
        text = text.replace(a, b)
    ziel.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(ziel, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(text)
    print(f"Angelegt: {ziel}\nTrag dort deine Zahlen ein und starte dann: money")


def importieren(datei):
    if not datei:
        raise Fehler("Welche Datei? Beispiel: money import umsaetze.csv")
    try:
        roh = Path(datei).expanduser().read_bytes()
    except OSError as e:
        raise Fehler(f"Datei nicht lesbar: {e}") from None
    r = daten.importiere(roh, daten_pfad())
    print(f"{r['neu']} neue Umsätze, {r['bekannt']} schon bekannt, {r['uebersprungen']} Zeilen übersprungen.")
    if r["bis"]:
        print(f"Zeitraum: {r['von']:%d.%m.%Y} bis {r['bis']:%d.%m.%Y}. Setz in [start] 'datum' auf den Tag danach und 'konto' auf den Stand an dem Tag.")


def ausgeben(zeilen, farbig):
    text = "\n".join(zeilen)
    if not farbig:
        text = ohne_farbe(text)
    zu_lang = sys.stdout.isatty() and len(zeilen) >= shutil.get_terminal_size().lines
    if zu_lang and shutil.which("less"):
        subprocess.run(["less", "-RS"], input=text.encode("utf-8"), check=False)
    else:
        print(text)


def zeige(a, farbig):
    if a.demo:
        k, roh = aus_dict(tomllib.loads(demo.KONFIG)), demo.umsaetze()
    else:
        k, roh = lade(konfig_pfad()), daten.lade_umsaetze(daten_pfad())
    if spaeter := sum(1 for u in roh if u[0] >= k.start):
        print(f"Hinweis: {spaeter} Umsätze liegen nach dem Planstart {k.start:%d.%m.%Y} und werden nicht gezeigt. "
              "Setz 'datum' und 'konto' in [start] neu.", file=sys.stderr)
    v = Ansicht(k, daten.buchungen(roh, k.regeln))
    breite = a.breite or shutil.get_terminal_size((80, 24)).columns
    was = a.ansicht
    if was == "":
        out = v.neben(breite)
    elif was == "vergleich":
        out = v.vergleich()
    elif was == "stats":
        out = fliessen(v.stats(), breite)
    elif was == "jahr":
        out = fliessen([v.jahr(j) for j in k.jahre], breite)
    elif was == "streifen":
        out = v.streifen()
    elif was == "reisen":
        out = v.reisen()
    elif was == "tage" or (was.isdigit() and int(was) in k.jahre):
        out = []
        for j in (k.jahre if was == "tage" else [int(was)]):
            out += v.jahr(j) + [""] + fliessen([v.monat(j, m, a.alles) for m in range(1, 13)], breite)
    elif (t := re.fullmatch(r"(\d{4})-(\d{1,2})", was)) and int(t[1]) in k.jahre and 1 <= int(t[2]) <= 12:
        out = v.monat(int(t[1]), int(t[2]), a.alles)
    else:
        raise Fehler(f"Unbekannte Ansicht '{was}'. Hilfe: money --help")
    ausgeben(out, farbig)


def main(argv=None):
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, "reconfigure"):
            s.reconfigure(encoding="utf-8")
    if os.name == "nt":
        os.system("")  # schaltet ANSI-Farben in der Windows-Konsole ein
    a = parser().parse_args(argv)
    farbig = a.farbe or (sys.stdout.isatty() and not os.getenv("NO_COLOR"))
    try:
        if a.ansicht == "init":
            init()
        elif a.ansicht == "import":
            importieren(a.datei)
        elif a.ansicht == "pfade":
            print(f"Konfiguration: {konfig_pfad()}\nUmsätze:       {daten_pfad()}")
        else:
            zeige(a, farbig)
        sys.stdout.flush()
    except Fehler as e:
        sys.exit(f"Fehler: {e}")
    except BrokenPipeError:
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())


if __name__ == "__main__":
    main()
