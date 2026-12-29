# Handover: ai-images-metadata ↔ darktable

> Anforderungen: [docs/requirements.md](docs/requirements.md) · Architektur: [docs/architecture.md](docs/architecture.md). Dieses Dokument hält Verlauf und Details der darktable-Anbindung fest; bei Widersprüchen gilt `docs/`.

Stand: 2026-12-27. Dieses Dokument fasst die bisherige Arbeit zusammen, damit Claude Code (oder ein Mensch) direkt weitermachen kann.

## Ziel

Das Python-Script `aim.py` erzeugt per lokalem Vision-LLM (Ollama) Headline, Beschreibung und Keywords für JPEGs und schreibt sie per exiftool als IPTC/XMP in die Datei. Es soll in den Foto-Workflow mit **darktable** eingebaut werden, als selbstgeschriebenes **Lua-Script** (Spaß am Selbermachen war ausdrücklich ein Aspekt). Eine fertige Fremdlösung wurde nicht gefunden bzw. nicht gebraucht.

Anforderungen des Nutzers (Jannis):
- Auslösung **beim Export** (Export-Storage in darktable), nicht als Lighttable-Button. Grund: `aim.py` kann nur JPEGs, RAWs müssen erst exportiert werden.
- Zusätzlich sollen Titel, Beschreibung und Keywords in **darktables eigene Datenbank** (`image.title`, `image.description`, `dt.tags`), damit sie in der Lighttable durchsuchbar sind.
- `aim.py` muss **ohne darktable weiter wie bisher** als CLI funktionieren (Opt-in-Flag).

## Dateien

| Datei | Zweck |
|---|---|
| `aim.py` | Haupt-Script (CLI). Neu: `--json`, lazy IPython-Import, exiftool-Pfad aus Config, Config/Ergebnisse relativ zum Scriptordner |
| `aim_config.json` | Modell, Keyword-Anzahl, Temperatur, Ton, neu: `exiftool_path` (`/opt/homebrew/bin/exiftool`) |
| `darktable/ai_metadata_storage.lua` | Referenzkopie des Lua-Export-Storage (siehe Hinweis unten) |

**Hinweis zur Lua-Datei:** Die produktive Datei liegt bei Jannis unter `~/.config/darktable/lua/cptcapture-lua-scripts/ai_metadata_storage.lua`. Die Kopie im Repo ist die Version, die in der Konversation geliefert wurde; die Platzhalter-Pfade `PYTHON` und `SCRIPT` oben in der Datei müssen angepasst werden, und die produktive Version kann davon abweichen. Vor Änderungen die produktive Datei lesen und die Repo-Kopie abgleichen.

## Änderungen an `aim.py` (alle abwärtskompatibel)

1. `from IPython.display import ...` ist nur noch ein try/except in `plt_img_base64`. Ohne IPython passiert nichts statt eines Absturzes.
2. Neues Flag `--json`: gibt pro Bild eine JSON-Zeile auf stdout aus. Logging läuft über `logging.basicConfig` auf stderr, stdout bleibt sauber.
3. `ExifToolHelper(executable=config.get("exiftool_path"))`; `None` bedeutet Suche im `PATH`. Nötig, weil darktable, aus dem Finder gestartet, nicht den Terminal-`PATH` hat (`/opt/homebrew/bin` fehlt).
4. `CONFIG_FILE` und `RESULTS_DIR` zeigen auf den Ordner von `aim.py` (`SCRIPT_DIR`), nicht auf das Arbeitsverzeichnis. Beim Aufruf aus darktable ist das Arbeitsverzeichnis sonst unvorhersehbar.

## Installation bei Jannis (macOS, Apple Silicon, Homebrew)

- darktable-Config: `/Users/jannis.wienert/.config/darktable/`
- `luarc`: `require "cptcapture-lua-scripts/ai_metadata_storage"` (erster Fehler war `require "ai_metadata"`, passte nicht zum Dateinamen)
- Lua-Datei: `~/.config/darktable/lua/cptcapture-lua-scripts/ai_metadata_storage.lua`
- `dkjson` wird per `require "lib/dkjson"` geladen. Es kommt aus `darktable-org/lua-scripts` (`lib/dkjson.lua`) oder muss nach `~/.config/darktable/lua/lib/dkjson.lua` kopiert werden. Laut Nutzer lädt alles fehlerfrei.
- Python-venv liegt im Repo (`venv/`), Ollama lokal, exiftool via Homebrew.
- Debug: darktable aus dem Terminal starten mit `/Applications/darktable.app/Contents/MacOS/darktable -d lua`.
- Nutzung: Bilder in der Lighttable markieren → Export-Modul → Ziel „AI Metadata (Ollama/exiftool)“ → Format JPEG → Export.

## Aktueller Stand

- Lua-Script lädt fehlerfrei in darktable (Nutzer: „Nun funktioniert alles“).
- `aim.py`-Änderungen sind eingebaut und kompilieren (`py_compile` OK).
- **Nicht verifiziert:** ein kompletter Export-Durchlauf mit echtem Bild. Zu prüfen: werden IPTC-Felder in die JPEG geschrieben (`exiftool -IPTC:Headline -IPTC:Caption-Abstract -IPTC:Keywords export.jpg`), und erscheinen Titel/Beschreibung/Tags am Original in darktable? Der exiftool-Pfad aus der Config wurde ebenfalls noch nicht in einem darktable-Lauf getestet.

## Erster Testlauf (2026-12-27)

- Infrastruktur läuft: Script wird als `cptcapture-lua-scripts/ai_metadata_storage` geladen, `aim.py` wird beim Export aufgerufen, Ollama (`qwen2.5vl:3b`) antwortet, exiftool schreibt IPTC/XMP in die exportierte JPEG (Log: "Successfully wrote metadata").
- Fehler: `JSON-Parsing fehlgeschlagen: no valid JSON value at line 1, column 1`. Vermutete Ursache: `display(HTML(...))` aus IPython druckt außerhalb eines Notebooks `<IPython.core.display.HTML object>` auf stdout, und Lua las nur die erste stdout-Zeile.
- Fix (noch ungetestet): `plt_img_base64` zeigt nur noch in Jupyter (`ZMQInteractiveShell`) etwas an; das Lua-Script sucht die erste stdout-Zeile, die mit `{` beginnt, und gibt bei Parse-Fehlern die rohe Zeile aus. Die produktive Lua-Datei liegt in `cptcapture-lua-scripts/` und muss von Hand mit der Repo-Kopie abgeglichen werden.
- Beobachtung: venv nutzt Python 3.14; `langchain_core` warnt wegen Pydantic V1 (nur Warnung auf stderr). Die Beschreibung des Modells ist mit ~700 Zeichen deutlich länger als das Limit von 300 Zeichen im Prompt; ggf. Prompt/Modell anpassen.

## Bekannte Schwächen und offene Punkte

1. **Blockierend:** `io.popen` blockiert die darktable-Oberfläche, solange das LLM rechnet (pro Bild Sekunden bis Minuten). Mögliche Verbesserung: asynchron arbeiten, oder erst alle Bilder exportieren und danach in `finalize` verarbeiten, oder `dt.control.dispatch`/Job mit Fortschrittsbalken.
2. **Nur erste stdout-Zeile** wird gelesen. Das passt für einzelne Bilder, bricht aber, wenn Bibliotheken Warnungen nach stdout schreiben. Alternative: JSON-Zeile mit Präfix markieren und danach filtern.
3. **Fehlerbehandlung:** Bei fehlgeschlagenem Ollama-Aufruf steht in `aim.py` „N/A“ als Headline. Das Lua-Script filtert „N/A“ beim Schreiben in die darktable-Felder, schreibt aber ggf. trotzdem leere IPTC-Daten. Prüfen, ob `process_image` bei fehlender Antwort überhaupt exiftool aufruft (aktuell nein, nur bei vorhandener Ollama-Antwort).
4. **Keywords doppelt:** Mehrfach-Export hängt die Tags erneut an; darktable vergibt dasselbe Tag nicht doppelt, Titel/Beschreibung werden aber jedes Mal überschrieben.
5. **Ziel-Dialog:** erledigt am 2026-12-29. darktable legt exportierte Dateien eines Lua-Storage im temporären Ordner ab, nicht in einem Ordner aus dem Export-Panel. Das Script hat jetzt ein eigenes Feld „Zielordner“, `aim.py --move-to` verschiebt die Datei dorthin.
6. **Pfade hartkodiert** in der Lua-Datei (`PYTHON`, `SCRIPT`). Besser: Konfiguration über Preferences (`dt.preferences`) oder Umgebungsvariable.
7. **Prompt/Sprache:** Der Prompt in `aim.py` ist englisch, die Keywords entsprechend englisch. Für die deutsche Keyword-Taxonomie (siehe darktable-Workflow des Nutzers) ggf. Sprache in der Config ergänzen.
8. Wenn nur `-overwrite_original` genutzt wird, gibt es keine Sicherung der exportierten Datei; das ist beim Export unkritisch, bei Direktaufruf auf Originale aber zu beachten.

## Hilfreiche Referenzen

- darktable Lua API (Storage, Tags, Image): https://docs.darktable.org/lua/stable/
- `dt_lua_image_t` Felder `title`, `description`, `creator`, `rights`, `publisher` sind schreibbar.
- `darktable.tags.create(name)` / `darktable.tags.attach(tag, image)`.
- `darktable.register_storage(name, label, store, finalize, supported, initialize)`.

## Arbeitsweise mit Jannis

- Antworten auf Deutsch.
- Bei Unklarheiten nachfragen statt raten (ausdrückliche Präferenz).
- Der Nutzer will verstehen und selbst bauen; Änderungen kurz erklären statt nur liefern.
