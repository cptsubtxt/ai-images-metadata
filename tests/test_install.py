import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import install


class Installation(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.d = Path(tmp.name)
        stumm = redirect_stdout(io.StringIO())
        stumm.__enter__()
        self.addCleanup(stumm.__exit__, None, None, None)

    def test_leere_konfiguration(self):
        install.darktable_einrichten(self.d)
        self.assertEqual((self.d / "luarc").read_text(), 'require "ai_metadata/ai_metadata_storage"\n')
        lua = (self.d / "lua/ai_metadata/ai_metadata_storage.lua").read_text(encoding="utf-8")
        self.assertIn(f"local PYTHON = [[{install.VENV_PYTHON}]]", lua)
        self.assertNotIn("@SCRIPT@", lua)

    def test_zweiter_lauf_aendert_nichts(self):
        install.darktable_einrichten(self.d)
        install.darktable_einrichten(self.d)
        self.assertEqual((self.d / "luarc").read_text().count("require"), 1)
        self.assertEqual(list(self.d.rglob("*.bak")), [])

    def test_vorhandene_luarc_ohne_zeilenende_bleibt(self):
        (self.d / "luarc").write_text('require "tools/script_manager"')
        install.darktable_einrichten(self.d)
        self.assertEqual((self.d / "luarc").read_text(),
                         'require "tools/script_manager"\nrequire "ai_metadata/ai_metadata_storage"\n')
        self.assertEqual(len(list(self.d.glob("luarc.*.bak"))), 1)

    def test_eigener_ort_wird_weiterverwendet_und_gesichert(self):
        luarc = '-- require "alt/ai_metadata_storage"\nrequire "eigene/ai_metadata_storage"'
        (self.d / "luarc").write_text(luarc)
        alt = self.d / "lua/eigene/ai_metadata_storage.lua"
        alt.parent.mkdir(parents=True)
        alt.write_text("-- alt")
        install.darktable_einrichten(self.d)
        self.assertEqual((self.d / "luarc").read_text(), luarc)
        self.assertIn("register_storage", alt.read_text(encoding="utf-8"))
        self.assertEqual(next(alt.parent.glob("*.bak")).read_text(), "-- alt")
        self.assertFalse((self.d / "lua/ai_metadata").exists())

    def test_ohne_darktable_ordner_klare_meldung(self):
        with self.assertRaisesRegex(install.Abbruch, "starte es einmal"):
            install.darktable_einrichten(self.d / "fehlt")

    def test_exiftool_pfad_erhaelt_andere_einstellungen(self):
        c = self.d / "c.json"
        c.write_text('{"model": "m", "exiftool_path": null}')
        install.exiftool_eintragen("C:\\Program Files\\ExifTool\\exiftool.exe", c)
        self.assertEqual(json.loads(c.read_text()), {"model": "m", "exiftool_path": "C:\\Program Files\\ExifTool\\exiftool.exe"})

    def test_nein_installiert_und_laedt_nichts(self):
        with mock.patch.object(install, "finde", return_value=None), mock.patch.object(install.shutil, "which", return_value="x"), \
                mock.patch.object(install, "ollama_modelle", return_value=[]), \
                mock.patch("builtins.input", return_value="n"), mock.patch.object(install.subprocess, "run") as run:
            with self.assertRaises(install.Abbruch):
                install.programm_sicherstellen("exiftool", False)
            with self.assertRaises(install.Abbruch):
                install.modell_sicherstellen("ollama", "gemma4:e4b", False)
            run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
