# Installation mit darktable

Am Ende gibt es in darktable das Export-Ziel „AI Metadata (Ollama/exiftool)“. Beim Export schreibt ein lokales KI-Modell Titel, Beschreibung und Schlagwörter in das JPEG und in die darktable-Datenbank. Die Bilder verlassen den Rechner nicht.

Du installierst darktable und Python, den Rest erledigt `install.py`.

| | Stand der Prüfung |
|---|---|
| macOS (Apple Silicon), darktable 5.6 | Einrichtung und Lua-Script getestet |
| Windows 10/11 | nach Dokumentation gebaut, **noch nicht auf einem echten Windows getestet** |

## Voraussetzungen

- 16 GB Arbeitsspeicher. Das Modell `gemma4:e4b` belegt davon auf dem Mac gut 9 GB.
- Etwa 12 GB freier Speicherplatz, das Modell allein braucht 7 bis 10 GB.
- darktable, einmal gestartet und wieder beendet. Erst dadurch entsteht der Konfigurationsordner.

## macOS

1. [Homebrew](https://brew.sh) installieren, falls noch nicht vorhanden.
2. Python und darktable installieren:

   ```bash
   brew install python
   ```
   ```bash
   brew install --cask darktable
   ```
3. darktable einmal starten und beenden.
4. Projekt laden, an einen Ort, an dem es bleiben kann:

   ```bash
   git clone https://github.com/cptsubtxt/ai-images-metadata.git
   ```
5. Einrichten:

   ```bash
   cd ai-images-metadata
   ```
   ```bash
   python3 install.py
   ```

## Windows

Alle Befehle in der PowerShell.

1. Python und darktable installieren:

   ```powershell
   winget install -e --id Python.Python.3.13
   ```
   ```powershell
   winget install -e --id darktable.darktable
   ```
2. darktable einmal starten und beenden.
3. Projekt laden: auf GitHub „Code“ → „Download ZIP“ und an einen Ort entpacken, an dem es bleiben kann. Mit installiertem Git geht auch `git clone`.
4. Eine **neue** PowerShell im Projektordner öffnen und einrichten:

   ```powershell
   py install.py
   ```

## Was `install.py` macht

1. Sucht exiftool und Ollama und bietet an, Fehlendes über Homebrew oder winget zu installieren.
2. Legt die Python-Umgebung `venv/` an und trägt den exiftool-Pfad in `aim_config.json` ein.
3. Startet Ollama und bietet an, das Modell aus `aim_config.json` zu laden.
4. Legt das Lua-Script im darktable-Ordner ab und trägt es in `luarc` ein. Vorhandene Dateien werden vorher als `.bak` gesichert.
5. Schickt ein erzeugtes Prüfbild durch die ganze Kette.

Vor Installationen und Downloads fragt es nach. Es kann beliebig oft laufen und ändert nur, was nötig ist.

| Option | Wirkung |
|---|---|
| `--ja` | beantwortet alle Rückfragen mit Ja |
| `--ohne-darktable` | richtet nur `aim.py` ein |
| `--ohne-test` | lässt den Testlauf aus |
| `--darktable-config <ordner>` | anderer Konfigurationsordner |

## Benutzen

1. darktable neu starten.
2. Bild auswählen, am besten zuerst ein einzelnes, unwichtiges.
3. Im Exportmodul als Ziel „AI Metadata (Ollama/exiftool)“ und als Format JPEG wählen.
4. Darunter bei „Zielordner“ den Ordner für die fertigen JPGs wählen. darktable merkt ihn sich.
5. Exportieren.

Ist der Dateiname im Zielordner schon vergeben, wird `_01`, `_02` … angehängt. Antwortet das Modell nicht, landet das JPG trotzdem dort, nur ohne neue Metadaten.

darktable reagiert erst wieder, wenn das Modell fertig ist. Das erste Bild dauerte auf einem M1 etwa 45 Sekunden, weitere rund 8 Sekunden.

**Texte immer prüfen.** In unserer Messung enthielt etwa jede vierte Ausgabe einen Fehler. Titel und Beschreibung des Bildes in der darktable-Datenbank werden überschrieben, Schlagwörter ergänzt.

## Wenn etwas nicht klappt

| Problem | Lösung |
|---|---|
| Export-Ziel fehlt | darktable ganz beenden und neu starten. Es erscheint nur beim Format JPEG. |
| Es wird nichts exportiert | Im Exportmodul einen Zielordner wählen. |
| „nicht im Zielordner …“ | Prüfen, ob der Ordner noch existiert und beschreibbar ist. Die Meldung nennt den Ort der Datei. |
| „keine Metadaten …“ | Ollama-App starten, dann `install.py` erneut ausführen: Der Testlauf zeigt die Fehlermeldung. |
| Sehr langsam | Andere große Programme schließen. Der Arbeitsspeicher reicht sonst nicht. |
| Projektordner verschoben | Ordner `venv` löschen und `install.py` erneut ausführen. |
| `py` wird nicht gefunden | Neue PowerShell öffnen oder `python install.py` verwenden. |

Meldungen des Lua-Scripts zeigt darktable, wenn es aus dem Terminal startet:

```bash
/Applications/darktable.app/Contents/MacOS/darktable -d lua
```

## Von Hand einrichten

Nur nötig, wenn `install.py` nicht verwendet werden soll.

1. exiftool und [Ollama](https://ollama.com/download) installieren, dann `ollama pull gemma4:e4b`.
2. Im Projektordner eine Umgebung anlegen und die Pakete installieren:
   - macOS: `python3 -m venv venv`, dann `venv/bin/python3 -m pip install -r requirements.txt`
   - Windows: `py -m venv venv`, dann `venv\Scripts\python.exe -m pip install -r requirements.txt`
3. In `aim_config.json` bei `exiftool_path` den vollständigen Pfad eintragen, unter Windows mit doppelten Backslashes.
4. `darktable/ai_metadata_storage.lua` nach `lua/ai_metadata/` im Konfigurationsordner kopieren und darin `@PYTHON@` und `@SCRIPT@` durch die vollständigen Pfade ersetzen:

   | System | Konfigurationsordner |
   |---|---|
   | macOS | `~/.config/darktable` |
   | Windows | `%LOCALAPPDATA%\darktable` |
5. In die Datei `luarc` im Konfigurationsordner diese Zeile eintragen:

   ```lua
   require "ai_metadata/ai_metadata_storage"
   ```

## Entfernen

1. Zeile mit `ai_metadata_storage` aus `luarc` löschen, dazu den Ordner `lua/ai_metadata`.
2. Projektordner löschen.
3. Modell löschen: `ollama rm gemma4:e4b`

Schon geschriebene Metadaten bleiben erhalten.
