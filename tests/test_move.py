import io
import json
import os
import sys
import tempfile
import unittest
from argparse import Namespace
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import aim


class Verschieben(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.quelle = Path(tmp.name) / "quelle"
        self.ziel = Path(tmp.name) / "Ziel ä"
        self.quelle.mkdir()
        self.ziel.mkdir()
        self.bild = self.quelle / "Bild ö.jpg"
        self.bild.write_text("neu")

    def ausfuehren(self, ziel):
        args = Namespace(report_only=False, json=True, move_to=str(ziel) if ziel else None)
        with mock.patch.object(aim, "process_image"), redirect_stdout(io.StringIO()) as out:  # Modell antwortet nicht
            aim.handle_image(str(self.bild), {}, None, args)
        return out.getvalue()

    def test_verschiebt_auch_ohne_modellantwort_und_meldet_pfad(self):
        ausgabe = self.ausfuehren(self.ziel)
        self.assertEqual(json.loads(ausgabe), {"moved_to": str(self.ziel / "Bild ö.jpg")})
        self.assertFalse(self.bild.exists())

    def test_ueberschreibt_nichts(self):
        (self.ziel / "Bild ö.jpg").write_text("alt")
        (self.ziel / "Bild ö_01.jpg").write_text("alt")
        self.ausfuehren(self.ziel)
        self.assertEqual((self.ziel / "Bild ö.jpg").read_text(), "alt")
        self.assertEqual((self.ziel / "Bild ö_02.jpg").read_text(), "neu")

    def test_fehlender_zielordner_laesst_datei_liegen(self):
        with self.assertLogs(level="ERROR"):
            self.assertEqual(self.ausfuehren(self.ziel / "fehlt"), "")
        self.assertTrue(self.bild.exists())

    def test_gleicher_ordner_bleibt(self):
        self.ausfuehren(self.quelle)
        self.assertEqual([p.name for p in self.quelle.iterdir()], ["Bild ö.jpg"])

    def test_ohne_option_unveraendert(self):
        self.assertEqual(self.ausfuehren(None), "")
        self.assertTrue(self.bild.exists())


if __name__ == "__main__":
    unittest.main()
