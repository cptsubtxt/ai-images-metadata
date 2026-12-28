"""Start: python -m unittest discover tests"""
import base64
import io
import os
import sys
import tempfile
import unittest
from unittest import mock

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "evaluation")]

import aim
import evaluate as ev

SOLL = {"pflicht": [["vogel", "tölpel"], ["see=", "meer"]], "bonus": [["basstölpel"]], "verboten": ["möwe", "eis="]}


def ergebnis(headline="Zwei Vögel am Meer", description="Ein Vogel sitzt auf dem Felsen und blickt auf das Meer.",
             keywords=("Vogel", "Meer", "Fels")):
    return {"headline": headline, "description": description, "keywords": list(keywords)}


class Parse(unittest.TestCase):
    def test_normal(self):
        self.assertEqual(aim.parse_response('Headline: "A b"\nDescription: "C."\nKeywords: x, "y"'), ("A b", "C.", ["x", "y"]))

    def test_fett_und_wert_in_naechster_zeile(self):
        self.assertEqual(aim.parse_response("**Headline:**\nA b\n\n**Description:** C.\n\n**Keywords:**\nx, y"), ("A b", "C.", ["x", "y"]))

    def test_fett_gesetzter_wert(self):
        self.assertEqual(aim.parse_response("**Headline:**\n**A b**\nDescription: C.\nKeywords: x"), ("A b", "C.", ["x"]))

    def test_leeres_feld_nimmt_nicht_das_naechste(self):
        self.assertEqual(aim.parse_response("Headline:\nDescription: C.\nKeywords: x"), ("N/A", "C.", ["x"]))

    def test_unerwartetes_format(self):
        self.assertEqual(aim.parse_response("Ein Bild."), ("N/A", "N/A", []))

    def test_prompt_enthaelt_config(self):
        p = aim.build_prompt({"tone": "knapp, sachlich", "keyword_count": 7})
        self.assertIn("List 7 relevant", p)
        self.assertIn("knapp and  sachlich tone", p)

    def test_deutscher_prompt(self):
        p = aim.build_prompt({"tone": "knapp, sachlich", "keyword_count": 3, "language": "de"})
        self.assertIn("Antworte nur auf Deutsch. Ton: knapp, sachlich.", p)
        self.assertIn("genau 3 Substantive", p)
        self.assertIn("Keywords: Radfahrer, Kreuzung, Regen\n", p)

    def test_denkmodus_wird_weitergereicht(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(aim, "OllamaLLM") as llm:
            bild = os.path.join(d, "a.jpg")
            Image.new("RGB", (8, 8)).save(bild)
            aim.get_ollama_response(bild, "p", 0.5, "m", False)
            self.assertIs(llm.call_args.kwargs["reasoning"], False)
            aim.get_ollama_response(bild, "p", 0.5, "m")
            self.assertIsNone(llm.call_args.kwargs["reasoning"])

    def test_bild_wird_nur_im_speicher_verkleinert(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(aim, "OllamaLLM") as llm:
            bild = os.path.join(d, "a.jpg")
            Image.new("RGB", (400, 200)).save(bild)
            for grenze, erwartet in ((None, (400, 200)), (100, (100, 50)), (900, (400, 200))):
                aim.get_ollama_response(bild, "p", 0.5, "m", False, grenze)
                gesendet = llm.return_value.bind.call_args.kwargs["images"][0]
                self.assertEqual(Image.open(io.BytesIO(base64.b64decode(gesendet))).size, erwartet)
            self.assertEqual(Image.open(bild).size, (400, 200))

    def test_unbekannte_sprache(self):
        with self.assertRaises(ValueError):
            aim.build_prompt({"tone": "a, b", "keyword_count": 3, "language": "fr"})


class Begriffe(unittest.TestCase):
    def test_wortanfang(self):
        self.assertTrue(ev.trifft("vogel", "Eine Vogelkolonie"))
        self.assertFalse(ev.trifft("vogel", "Seevogel"))

    def test_ganzes_wort(self):
        self.assertTrue(ev.trifft("eis=", "Das Eis."))
        self.assertFalse(ev.trifft("eis=", "Eisenbahn"))

    def test_umlaut_zerlegt(self):
        self.assertTrue(ev.trifft("möwe", "Mo\u0308wen"))


class Bewertung(unittest.TestCase):
    def test_inhalt(self):
        b = ev.bewerte(ergebnis(), SOLL, 3)
        self.assertEqual((b["pflicht"], b["bonus"], b["falsch"]), (1.0, 0.0, []))
        b = ev.bewerte(ergebnis(headline="Möwe auf Eis"), SOLL, 3)
        self.assertEqual(b["falsch"], ["möwe", "eis"])

    def test_form_ok(self):
        self.assertEqual(ev.bewerte(ergebnis(), SOLL, 3)["formfehler"], [])

    def test_formfehler(self):
        f = lambda n=3, **k: ev.bewerte(ergebnis(**k), SOLL, n)["formfehler"]
        self.assertEqual(f(headline="a b c d e f g h i"), ["headline_lang"])
        self.assertEqual(f(description="x" * 301), ["beschreibung_lang"])
        self.assertEqual(f(n=5), ["keyword_anzahl"])
        self.assertEqual(f(keywords=("Meer", "meer", "Fels")), ["keyword_doppelt"])
        self.assertEqual(f(keywords=("ü" * 33, "a", "b")), ["keyword_lang"])
        self.assertEqual(f(headline="N/A"), ["feld_fehlt"])
        self.assertEqual(f(keywords=()), ["feld_fehlt", "keyword_anzahl"])

    def test_keine_antwort(self):
        b = ev.bewerte(None, SOLL, 3)
        self.assertEqual((b["pflicht"], b["formfehler"], b["deutsch"]), (0.0, ["keine_antwort"], False))

    def test_stil(self):
        b = ev.bewerte(ergebnis(description="Das Bild zeigt eine majestätische Szene und das Meer."), SOLL, 3)
        self.assertEqual((b["floskeln"], b["einleitung"]), (["majestät"], True))

    def test_laufzeit_nur_erster_lauf(self):
        zeilen = [{"lauf": 1, "sekunden": 27.0}, {"lauf": 2, "sekunden": 4.0}, {"lauf": 3, "sekunden": 4.0}]
        self.assertEqual(ev.laufzeit(zeilen), 27.0)

    def test_sprache(self):
        self.assertTrue(ev.ist_deutsch("Ein Vogel sitzt auf dem Felsen und blickt auf das Meer."))
        self.assertFalse(ev.ist_deutsch("A bird is sitting on the rock and looks at the sea."))
        self.assertFalse(ev.ist_deutsch("N/A"))


if __name__ == "__main__":
    unittest.main()
