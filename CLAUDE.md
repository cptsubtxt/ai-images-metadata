# CLAUDE.md

Projekt: `aim.py` erzeugt per Ollama (Vision-LLM) Headline/Beschreibung/Keywords für JPEGs und schreibt sie per exiftool als IPTC/XMP. Eine darktable-Lua-Integration (Export-Storage) ruft das Script beim Export auf und schreibt die Werte zusätzlich in darktables Datenbank.

**Start hier:** `docs/requirements.md` (Anforderungen, Stand, nächster Schritt) und `docs/architecture.md` (Aufbau, bekannte Schwächen). `HANDOVER.md` enthält Verlauf und Details zu darktable.

## Befehle

```bash
source venv/bin/activate
python aim.py <bild.jpg|ordner>              # schreibt IPTC/XMP, Bericht in metadata-run-*.txt
python aim.py --report-only <pfad>           # nichts schreiben
python aim.py --json <bild.jpg>              # zusätzlich eine JSON-Zeile auf stdout (für darktable)
```

Voraussetzungen: Ollama läuft (Modell aus `aim_config.json`), `exiftool` installiert (`/opt/homebrew/bin/exiftool`, in `aim_config.json` als `exiftool_path`).

## Regeln

- `aim.py` muss auch ohne darktable unverändert nutzbar bleiben. Neue Funktionen hinter Flags.
- stdout nur für die `--json`-Zeile verwenden, Logging läuft auf stderr.
- Config und Ergebnisdateien liegen relativ zum Scriptordner, nicht zum Arbeitsverzeichnis.
- Nur JPEGs werden verarbeitet.
- Produktive Lua-Datei: `~/.config/darktable/lua/cptcapture-lua-scripts/ai_metadata_storage.lua`; Repo-Kopie unter `darktable/`. Vor Änderungen beide abgleichen.
- Tests der Lua-Seite: darktable mit `-d lua` aus dem Terminal starten.
- Prompt- oder Modelländerungen mit `python evaluation/evaluate.py` messen (siehe `docs/evaluation.md`). `--teil kontrolle` erst zur abschließenden Bewertung.
- `experiments/` ist Referenzcode und gehört nicht zum Produkt.
- Nicht committen: `*.bak`, `venv/`, Testbilder, `metadata-run-*.txt`.
- Antworten auf Deutsch; bei Unklarheit nachfragen statt raten.
