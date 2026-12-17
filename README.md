# money-cli

**Dein Geld als Kalender im Terminal.** Zwei Jahre nebeneinander: links, was wirklich passiert ist, rechts dein Plan. Du siehst, wann Geld kommt, wann Schulden weg sind und was am Jahresende übrig bleibt.

![Beide Jahre nebeneinander, mit erfundenen Beispieldaten](bilder/demo.svg)

- **Alles bleibt bei dir:** kein Konto, keine Cloud, keine Internetverbindung.
- **Keine Abhängigkeiten:** nur Python ab 3.11. Tests laufen unter Linux, macOS und Windows.
- **Passt sich an:** Je breiter das Fenster, desto mehr Monate stehen nebeneinander.

## Installieren

```bash
pipx install git+https://github.com/bogtube/money-cli
```

Ohne pipx:

```bash
git clone https://github.com/bogtube/money-cli
cd money-cli
python3 -m money_cli --demo
```

## Ausprobieren

```bash
money --demo          # erfundene Daten, nichts einzurichten
money stats --demo
```

## Mit deinen Zahlen

1. `money init` legt eine kommentierte Konfiguration an. Wo sie liegt, zeigt `money pfade`.
2. Trag Kontostand, regelmäßige Einnahmen und Ausgaben ein. Einnahmen sind positiv, Ausgaben negativ.
3. Starte `money`.

```toml
[start]
datum = 2027-01-01     # ab hier wird geplant
konto = 640.00

[leben]
pro_tag = 15           # Essen, Alltag, Freizeit

[schuld]
name = "Kreditkarte"
offen = 1800
zins_prozent = 19.9

[[buchung]]
name = "Lohn"
betrag = 980
tag = "ende"           # letzter Tag des Monats

[[buchung]]
name = "Miete"
betrag = -420
tag = 1
```

Alle Möglichkeiten stehen in der [Vorlage](money_cli/vorlage.toml): einmalige Ausgaben, Termine, Lernphasen, Urlaub, Reisen und Regeln für Umsätze.

### Echte Umsätze einlesen

```bash
money import umsaetze.csv
```

Das liest CSV-Dateien, die eine Kopfzeile mit Datum und Betrag haben. Getestet sind das Format von N26 und ein typischer deutscher Export mit Semikolon. Dieselbe Datei zweimal einzulesen verdoppelt nichts. Gezeigt werden Umsätze **vor** dem Startdatum; setz `datum` und `konto` danach auf den neuesten Stand.

## Ansichten

| Befehl | Zeigt |
|---|---|
| `money` | beide Jahre nebeneinander mit allen Zahlen |
| `money stats` | Standardmonat, Schulden, Jahresende |
| `money vergleich` | Einnahmen und Ausgaben beider Jahre |
| `money jahr` | Monatsübersicht mit Konto und Schulden |
| `money 2027-03` | ein Monat, jeder Tag mit Beträgen (`-a` zeigt jede Buchung) |
| `money tage` | beide Jahre Tag für Tag |
| `money streifen` | ein Monat pro Zeile, mit Emojis |
| `money reisen` | geplante Reisen und was danach übrig bleibt |

Lange Ausgaben öffnen sich in `less`: Pfeiltasten zum Scrollen, `G` ans Ende, `q` zum Beenden.

## So wird gerechnet

Das Programm geht jeden Tag durch und verbucht, was an ihm anfällt. Einmal im Monat (`[sparen] tag`) legt es alles zurück, was bis zum nächsten Mal nicht gebraucht wird. Das Geld geht erst in die Schulden, danach ins Ersparte. Ein Puffer bleibt auf dem Konto.

Der Plan ist eine Schätzung und keine Finanzberatung. Er ist nur so gut wie deine Zahlen, vor allem die Ausgaben pro Tag.

## Deine Daten

Konfiguration und Umsätze liegen nur auf deinem Rechner. Unter Linux und macOS kann nur dein Benutzer sie lesen. Andere Orte kannst du mit `MONEY_CONFIG` und `MONEY_DATA` festlegen. Lade diese Dateien nie irgendwo hoch, auch nicht in einen Fehlerbericht.

## Mitmachen

Fehler und Ideen gern als [Issue](https://github.com/bogtube/money-cli/issues). Tests startest du mit `python3 -m unittest discover -s tests`.

## English

A money calendar for your terminal: two years side by side, past transactions on the left, your plan on the right. It shows when debts are paid off and how much you will have saved. No dependencies, no cloud. The interface is in German. Try it with `money --demo`.

## Lizenz

[MIT](LICENSE)
