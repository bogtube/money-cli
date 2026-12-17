import contextlib
import datetime as dt
import io
import os
import tempfile
import tomllib
import unittest
from pathlib import Path
from unittest import mock

from money_cli import cli, config, daten, demo, plan
from money_cli.ansicht import Ansicht, laenge

D = dt.date


def konfig(extra="", konto=500, leben=10):
    return config.aus_dict(tomllib.loads(f"""
[allgemein]
jahre = [2026, 2027]
[start]
datum = 2027-01-01
konto = {konto}
[leben]
pro_tag = {leben}
""" + extra))


SCHULD = '[schuld]\nname = "Karte"\noffen = 300\nzins_prozent = 12\n'
LOHN = '[[buchung]]\nname = "Lohn"\nbetrag = 1000\ntag = "ende"\n'


class Plan(unittest.TestCase):
    def test_geld_geht_nicht_verloren(self):
        k = konfig(SCHULD + LOHN)
        b, st = plan.rechne(k)
        konto, schuld, spar = st[D(2027, 12, 31)]
        self.assertAlmostEqual(konto + spar, 500 + sum(x[2] for x in b if x[3] not in (daten.SPAREN, daten.NEUTRAL)), 2)
        self.assertEqual(schuld, 0)

    def test_automatische_rate_haelt_puffer(self):
        _, st = plan.rechne(konfig("[sparen]\npuffer = 100\n" + LOHN))
        self.assertGreaterEqual(min(v[0] for v in st.values()), 99.99)

    def test_schuld_vor_ersparnis(self):
        _, st = plan.rechne(konfig(SCHULD + LOHN))
        for _, schuld, spar in st.values():
            self.assertFalse(schuld > 0.01 and spar > 0.01)

    def test_monatsende_im_februar(self):
        b, _ = plan.rechne(konfig(LOHN))
        self.assertIn(D(2027, 2, 28), [x[0] for x in b if x[1] == "Lohn"])
        self.assertEqual(sum(x[1] == "Lohn" for x in b), 12)

    def test_pause_ohne_leben(self):
        z = '[[zeitraum]]\nname = "Weg"\nart = "pause"\nvon = 2027-03-01\nbis = 2027-03-10\nohne_leben = true\n'
        b, _ = plan.rechne(konfig(z))
        self.assertEqual(sum(x[1] == "Leben" and x[0].month == 3 for x in b), 21)

    def test_feste_rate_ersetzt_automatik(self):
        b, _ = plan.rechne(konfig(SCHULD + LOHN + "[[rate]]\ndatum = 2027-01-08\nbetrag = 50\n"))
        self.assertEqual([x[2] for x in b if x[0] == D(2027, 1, 8) and x[3] == daten.TILGUNG], [-50])


class Import(unittest.TestCase):
    N26 = ('"Booking Date","Value Date","Partner Name","Partner Iban",Type,"Payment Reference","Account Name","Amount (EUR)"\n'
           '2026-05-02,2026-05-02,Laden,,Presentment,,Konto,-4.50\n2026-05-02,2026-05-02,Laden,,Presentment,,Konto,-4.50\n').encode()
    DEUTSCH = "Konto;DE00\n\nBuchungstag;Beguenstigter/Zahlungspflichtiger;Verwendungszweck;Betrag\n03.05.26;Bäcker;Brot;-1.234,56\nkaputt;x;y;z\n".encode("cp1252")

    def test_formate(self):
        self.assertEqual(len(daten.lies_bank_csv(self.N26)[0]), 2)
        self.assertEqual(daten.lies_bank_csv(self.DEUTSCH), ([(D(2026, 5, 3), "Bäcker", -1234.56, "Brot")], 1))

    def test_zahlen(self):
        for s, v in (("1.234,56 €", 1234.56), ("-4.50", -4.5), ("1,234.50", 1234.5), ("−7,00", -7)):
            self.assertEqual(daten.zahl(s), v)

    def test_erneuter_import_verdoppelt_nichts(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "a" / "u.csv"
            self.assertEqual(daten.importiere(self.N26, p)["neu"], 2)
            self.assertEqual(daten.importiere(self.N26, p)["neu"], 0)
            self.assertEqual(len(daten.lade_umsaetze(p)), 2)
            if os.name == "posix":
                self.assertEqual(p.stat().st_mode & 0o777, 0o600)

    def test_ohne_kopfzeile(self):
        with self.assertRaises(config.Fehler):
            daten.lies_bank_csv(b"a,b\n1,2\n")


class Anzeige(unittest.TestCase):
    def test_passt_in_jede_breite(self):
        k = config.aus_dict(tomllib.loads(demo.KONFIG))
        v = Ansicht(k, daten.buchungen(demo.umsaetze(), k.regeln), D(2026, 12, 1))
        for w in (80, 120, 160, 230, 300, 400):
            self.assertLessEqual(max(laenge(z) for z in v.neben(w)), w)

    def lauf(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            cli.main(list(args))
        return out.getvalue()

    def test_alle_ansichten(self):
        for a in ([], ["vergleich"], ["stats"], ["jahr"], ["tage"], ["streifen"], ["reisen"], ["2027"], ["2027-03", "-a"]):
            text = self.lauf(*a, "--demo")
            self.assertGreater(len(text), 200, a)
            self.assertNotIn("\033", text)

    def test_vorlage_ist_gueltig(self):
        with tempfile.TemporaryDirectory() as t, mock.patch.dict(os.environ, {"MONEY_CONFIG": f"{t}/c.toml", "MONEY_DATA": f"{t}/u.csv"}):
            self.assertIn("Angelegt", self.lauf("init"))
            self.assertIn("Standardmonat", self.lauf("stats"))
            with self.assertRaises(SystemExit):
                cli.main(["init"])

    def test_vorlage_mit_allen_beispielen(self):
        text = (Path(cli.__file__).parent / "vorlage.toml").read_text(encoding="utf-8")
        text = text.replace("{heute}", "2026-12-01").replace("{jahr1}", "2027").replace("{jahr}", "2026")
        zeilen = [z[2:] if z.startswith("# ") and ("=" in z or z.startswith("# [")) and "----" not in z else z for z in text.split("\n")]
        k = config.aus_dict(tomllib.loads("\n".join(z for z in zeilen if "Konfiguration für" not in z and "Besondere" not in z)))
        self.assertEqual((len(k.reisen), len(k.termine), len(k.regeln), k.schuld["offen"]), (1, 1, 1, 1000))

    def test_verstaendliche_fehler(self):
        with self.assertRaisesRegex(config.Fehler, "Datum"):
            config.aus_dict({"start": {"datum": "2027-01-01", "konto": 1}})


if __name__ == "__main__":
    unittest.main()
