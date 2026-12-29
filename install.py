"""Richtet ai-images-metadata samt darktable-Anbindung ein (macOS und Windows).

macOS:    python3 install.py
Windows:  py install.py

Kann beliebig oft laufen: Vorhandenes bleibt bestehen, geänderte Dateien werden vorher gesichert.
Anleitung: docs/installation.md
"""
import argparse
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
WINDOWS = platform.system() == "Windows"
MAC = platform.system() == "Darwin"
CONFIG = ROOT / "aim_config.json"
LUA_VORLAGE = ROOT / "darktable" / "ai_metadata_storage.lua"
LUA_MODUL = "ai_metadata/ai_metadata_storage"
VENV_PYTHON = ROOT / "venv" / ("Scripts/python.exe" if WINDOWS else "bin/python3")
OLLAMA_API = "http://127.0.0.1:11434/api/tags"

# Programm -> Installationsbefehl je System
PAKETE = {
    "exiftool": (["winget", "install", "-e", "--id", "OliverBetz.ExifTool"] if WINDOWS else ["brew", "install", "exiftool"]),
    "ollama": (["winget", "install", "-e", "--id", "Ollama.Ollama"] if WINDOWS else ["brew", "install", "--cask", "ollama-app"]),
}


class Abbruch(Exception):
    """Einrichtung kann nicht weitergehen; der Text sagt, was zu tun ist."""


def schritt(text):
    print(f"\n== {text}", flush=True)


def frage(text, ja_zu_allem):
    if ja_zu_allem:
        print(f"{text} [J/n] j")
        return True
    try:
        return input(f"{text} [J/n] ").strip().lower() in ("", "j", "ja", "y", "yes")
    except EOFError:
        return False


def umgebung(name):
    return Path(os.environ.get(name) or "/nicht-vorhanden")


def kandidaten(programm):
    """Übliche Orte. Nötig, weil PATH nach einer frischen Installation noch veraltet ist."""
    if WINDOWS:
        ordner = {"exiftool": "ExifTool", "ollama": "Ollama"}[programm]
        return [basis / ordner / f"{programm}.exe" for basis in
                (umgebung("LOCALAPPDATA") / "Programs", umgebung("ProgramFiles"), umgebung("ProgramFiles(x86)"))]
    orte = [Path("/opt/homebrew/bin"), Path("/usr/local/bin")]
    if programm == "ollama":
        orte.append(Path("/Applications/Ollama.app/Contents/Resources"))
    return [ort / programm for ort in orte]


def finde(programm):
    gefunden = shutil.which(programm)
    if gefunden:
        return gefunden
    return next((str(k) for k in kandidaten(programm) if k.is_file()), None)


def programm_sicherstellen(programm, ja):
    pfad = finde(programm)
    if not pfad:
        befehl = PAKETE[programm]
        text = " ".join(befehl)
        if not shutil.which(befehl[0]):
            quelle = "https://exiftool.org" if programm == "exiftool" else "https://ollama.com/download"
            raise Abbruch(f"{programm} fehlt, und {befehl[0]} ist nicht verfügbar.\n"
                          f"Installiere {programm} von {quelle} und starte install.py erneut.")
        if not frage(f"{programm} fehlt. Jetzt installieren mit: {text}?", ja):
            raise Abbruch(f"Ohne {programm} geht es nicht weiter. Befehl: {text}")
        subprocess.run(befehl, check=False)
        pfad = finde(programm)
        if not pfad:
            raise Abbruch(f"{programm} wurde nicht gefunden. Öffne ein neues Terminal und starte install.py erneut.")
    print(f"{programm}: {pfad}")
    return pfad


def ollama_modelle():
    """Namen der geladenen Modelle; None, wenn Ollama nicht läuft."""
    try:
        with urllib.request.urlopen(OLLAMA_API, timeout=3) as antwort:
            return [m["name"] for m in json.load(antwort)["models"]]
    except (OSError, ValueError, KeyError):
        return None


def ollama_starten(ollama):
    if ollama_modelle() is not None:
        return
    print("Ollama wird gestartet …")
    if MAC and Path("/Applications/Ollama.app").exists():
        subprocess.run(["open", "-a", "Ollama"], check=False)
    else:
        extra = {"creationflags": 0x00000008} if WINDOWS else {"start_new_session": True}  # 8: vom Terminal gelöst
        subprocess.Popen([ollama, "serve"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **extra)
    for _ in range(30):
        time.sleep(1)
        if ollama_modelle() is not None:
            return
    raise Abbruch("Ollama antwortet nicht. Starte die Ollama-App und dann install.py erneut.")


def modell_sicherstellen(ollama, modell, ja):
    name = modell if ":" in modell else modell + ":latest"
    if name in (ollama_modelle() or []):
        print(f"Modell {modell} ist vorhanden.")
        return
    if not frage(f"Modell {modell} fehlt (mehrere GB, gemma4:e4b etwa 7 bis 10 GB). Jetzt laden?", ja):
        raise Abbruch(f"Ohne Modell geht es nicht weiter. Befehl: ollama pull {modell}")
    if subprocess.run([ollama, "pull", modell], check=False).returncode:
        raise Abbruch(f"Das Modell konnte nicht geladen werden. Später erneut: ollama pull {modell}")


def venv_einrichten():
    if not VENV_PYTHON.exists():
        subprocess.run([sys.executable, "-m", "venv", str(ROOT / "venv")], check=True)
    subprocess.run([str(VENV_PYTHON), "-m", "pip", "install", "--quiet", "--disable-pip-version-check",
                    "-r", str(ROOT / "requirements.txt")], check=True)
    print(f"Python-Umgebung: {VENV_PYTHON}")


def sichern(datei):
    ziel = datei.with_name(f"{datei.name}.{datetime.now():%Y%m%d-%H%M%S}.bak")
    shutil.copy2(datei, ziel)
    print(f"Sicherung: {ziel}")


def schreiben(datei, text):
    """Schreibt nur bei Änderungen und sichert vorher. Gibt zurück, ob geschrieben wurde."""
    if datei.exists():
        if datei.read_text(encoding="utf-8") == text:
            return False
        sichern(datei)
    datei.parent.mkdir(parents=True, exist_ok=True)
    datei.write_text(text, encoding="utf-8", newline="\n")
    return True


def exiftool_eintragen(pfad, config_datei=CONFIG):
    """darktable kennt den PATH des Terminals nicht, deshalb steht der volle Pfad in der Config."""
    config = json.loads(config_datei.read_text(encoding="utf-8"))
    if config.get("exiftool_path") != pfad:
        config["exiftool_path"] = pfad
        config_datei.write_text(json.dumps(config, indent=4) + "\n", encoding="utf-8")
        print(f"exiftool_path in {config_datei.name} eingetragen.")


def darktable_ordner():
    return umgebung("LOCALAPPDATA") / "darktable" if WINDOWS else Path.home() / ".config" / "darktable"


def darktable_einrichten(ordner):
    """Legt das Lua-Script ab und lädt es über luarc. Ein schon eingetragenes Script wird an seinem Ort ersetzt."""
    if not ordner.is_dir():
        raise Abbruch(f"Kein darktable-Ordner unter {ordner}.\n"
                      "Installiere darktable, starte es einmal, beende es und starte install.py erneut.")
    luarc = ordner / "luarc"
    inhalt = luarc.read_text(encoding="utf-8") if luarc.exists() else ""
    vorhanden = re.search(r"""^[ \t]*require[ \t(]*["']([^"']*ai_metadata_storage)["']""", inhalt, re.M)
    modul = vorhanden.group(1) if vorhanden else LUA_MODUL

    script = LUA_VORLAGE.read_text(encoding="utf-8")
    script = script.replace("@PYTHON@", str(VENV_PYTHON)).replace("@SCRIPT@", str(ROOT / "aim.py"))
    ziel = ordner / "lua" / (modul + ".lua")
    neu = schreiben(ziel, script)
    print(f"Lua-Script {'geschrieben' if neu else 'unverändert'}: {ziel}")

    if not vorhanden:
        if inhalt and not inhalt.endswith("\n"):
            inhalt += "\n"
        schreiben(luarc, inhalt + f'require "{LUA_MODUL}"\n')
        print(f"Eingetragen in: {luarc}")


def testlauf():
    """Ein erzeugtes Bild durch die ganze Kette: Modell fragen, Antwort lesen, Metadaten schreiben."""
    print("Das erste Bild dauert länger, weil das Modell geladen wird …", flush=True)
    vorher = set(ROOT.glob("metadata-run-*.txt"))
    with tempfile.TemporaryDirectory() as tmp:
        bild = Path(tmp) / "Prüfbild ä.jpg"  # Umlaut und Leerzeichen absichtlich
        subprocess.run([str(VENV_PYTHON), "-c",
                        "import sys; from PIL import Image, ImageDraw; b = Image.new('RGB', (640, 480), 'skyblue'); "
                        "d = ImageDraw.Draw(b); d.rectangle((0, 330, 640, 480), fill='green'); "
                        "d.ellipse((450, 50, 550, 150), fill='yellow'); b.save(sys.argv[1])", str(bild)], check=True)
        lauf = subprocess.run([str(VENV_PYTHON), "-W", "ignore", str(ROOT / "aim.py"), "--json", str(bild)],
                              capture_output=True, text=True, encoding="utf-8", errors="replace")
        for bericht in set(ROOT.glob("metadata-run-*.txt")) - vorher:
            bericht.unlink()
        zeile = next((z for z in lauf.stdout.splitlines() if z.startswith("{")), None)
        if not zeile or "Successfully wrote metadata" not in lauf.stderr:
            raise Abbruch("Der Testlauf ist fehlgeschlagen. Letzte Meldungen:\n" + "\n".join(lauf.stderr.splitlines()[-8:]))
    print(f"Funktioniert. Headline zum Prüfbild: {json.loads(zeile)['headline']}")


def main():
    p = argparse.ArgumentParser(description="Richtet ai-images-metadata und die darktable-Anbindung ein.")
    p.add_argument("--ja", action="store_true", help="alle Rückfragen mit Ja beantworten (auch Downloads)")
    p.add_argument("--ohne-darktable", action="store_true", help="nur aim.py einrichten")
    p.add_argument("--ohne-test", action="store_true", help="Testlauf am Ende auslassen")
    p.add_argument("--darktable-config", type=Path, help="anderer darktable-Konfigurationsordner")
    a = p.parse_args()
    try:
        if sys.version_info < (3, 10):
            raise Abbruch(f"Python 3.10 oder neuer ist nötig, gefunden: {platform.python_version()}.\n"
                          + ("Installieren: winget install -e --id Python.Python.3.13" if WINDOWS
                             else "Installieren: brew install python"))
        schritt("1/5 Programme")
        exiftool = programm_sicherstellen("exiftool", a.ja)
        ollama = programm_sicherstellen("ollama", a.ja)
        schritt("2/5 Python-Umgebung")
        venv_einrichten()
        exiftool_eintragen(exiftool)
        schritt("3/5 Modell")
        ollama_starten(ollama)
        modell_sicherstellen(ollama, json.loads(CONFIG.read_text(encoding="utf-8"))["model"], a.ja)
        schritt("4/5 darktable")
        if a.ohne_darktable:
            print("übersprungen")
        else:
            darktable_einrichten(a.darktable_config or darktable_ordner())
        schritt("5/5 Testlauf")
        if a.ohne_test:
            print("übersprungen")
        else:
            testlauf()
    except Abbruch as e:
        sys.exit(f"\nABGEBROCHEN: {e}")
    except subprocess.CalledProcessError as e:
        sys.exit(f"\nABGEBROCHEN: Befehl fehlgeschlagen: {e}")
    print("\nFertig." + ("" if a.ohne_darktable else " Starte darktable neu. Im Exportmodul gibt es jetzt das Ziel "
                                                     "„AI Metadata (Ollama/exiftool)“."))


if __name__ == "__main__":
    for strom in (sys.stdout, sys.stderr):
        if hasattr(strom, "reconfigure"):
            strom.reconfigure(errors="replace")  # alte Windows-Konsolen können nicht jedes Zeichen darstellen
    main()
