# Architektur

Stand: 2026-12-27. Beschreibt den Ist-Zustand. Was das Projekt leisten soll, steht in [requirements.md](requirements.md).

## Überblick

```mermaid
flowchart LR
    CLI[Kommandozeile] --> AIM[aim.py]
    DT[darktable-Export] --> LUA[Lua-Storage]
    LUA -->|"--json, JPEG-Pfad"| AIM
    CFG[(aim_config.json)] --> AIM
    AIM -->|Prompt + Bild| OLL[Ollama]
    OLL -->|Text| AIM
    AIM -->|exiftool| JPG[(IPTC/XMP/EXIF im JPEG)]
    AIM --> REP[(metadata-run-*.txt)]
    AIM -->|JSON-Zeile auf stdout| LUA
    LUA --> DB[(darktable-Datenbank)]
```

`aim.py` enthält die gesamte Logik und kennt darktable nicht. Integrationen rufen es als Prozess auf und lesen JSON. Eine XnView-Anbindung gibt es noch nicht; sie kann denselben Weg nutzen.

## Bausteine

| Baustein | Aufgabe |
|---|---|
| `aim.py` | Bild laden, Modell fragen, Antwort zerlegen, Metadaten schreiben, Bericht führen |
| `aim_config.json` | Einstellungen |
| `darktable/ai_metadata_storage.lua` | Repo-Kopie des Export-Storage, Pfade sind Platzhalter |
| Ollama | führt das Vision-Modell lokal aus |
| exiftool | schreibt die Metadaten |
| `install.py` | richtet Umgebung, Modell, Config und darktable ein |
| `evaluation/evaluate.py` | misst die Qualität anhand der Soll-Werte, nutzt Prompt, Modellaufruf und Zerlegung aus `aim.py` |
| `tests/` | Unit-Tests für Zerlegung und Bewertung |
| `experiments/` | frühe Versuche, nicht Teil des Ablaufs |

## Ablauf in `aim.py`

1. `main` liest Argumente und Config, legt den Bericht an und geht die JPEGs nacheinander durch. Ordner werden nicht rekursiv gelesen.
2. `build_prompt` baut den Prompt aus Sprache, Ton und Keyword-Anzahl. Die Feldnamen bleiben auch auf Deutsch englisch, weil `parse_response` danach sucht.
3. `get_ollama_response` kodiert das Bild neu als JPEG/Base64, auf Wunsch verkleinert (`max_image_size`), und ruft das Modell über LangChain auf.
4. `parse_response` durchsucht die Antwort zeilenweise nach `Headline:`, `Description:` und `Keywords:`. Fett gesetzte Feldnamen und ein Wert in der Folgezeile werden erkannt.
5. exiftool schreibt die Werte in die Datei (entfällt mit `--report-only`).
6. Mit `--json` folgt eine Zeile auf stdout.
7. Das Ergebnis kommt in den Bericht. Am Ende wird die Datei auf `metadata-run-<Zeit>-<Anzahl>_images.txt` umbenannt.

## Schnittstellen

### Metadatenfelder

| Wert | Felder |
|---|---|
| Headline | `IPTC:Headline`, `XMP-dc:Title` |
| Beschreibung | `IPTC:Caption-Abstract`, `XMP-dc:Description`, `EXIF:UserComment` |
| Keywords | `IPTC:Keywords`, `XMP-dc:Subject` |

Geschrieben wird mit `-overwrite_original`: keine Sicherungskopie, vorhandene Werte dieser Felder werden ersetzt. Ausnahme: Liefert das Modell keine Keywords, bleiben die alten stehen und passen dann eventuell nicht zur neuen Headline.

### JSON-Ausgabe

```json
{"path": "bild.jpg", "headline": "…", "description": "…", "keywords": ["…"]}
```

Mit `--move-to <ordner>` wird jedes Bild danach in diesen vorhandenen Ordner verschoben, ohne Dateien zu überschreiben. Zusammen mit `--json` folgt dann eine zweite Zeile: `{"moved_to": "…"}`. Mit `--report-only` ist die Option nicht kombinierbar.

Antwortet das Modell nicht, fehlt die Metadaten-Zeile für dieses Bild. Der Exit-Code bleibt 0.

### Konfiguration

`aim_config.json` liegt neben `aim.py`. Fehlt die Datei, wird sie mit Standardwerten angelegt.

| Schlüssel | Bedeutung | Standard im Code |
|---|---|---|
| `model` | Ollama-Modell | `llava` |
| `keyword_count` | Anzahl Keywords | `5` |
| `temperature` | Streuung der Antworten | `0.5` |
| `language` | Sprache von Prompt und Ergebnis, `en` oder `de` | `en` |
| `thinking` | Nachdenken vor der Antwort: `false` aus, `true` an (langsam), `null` Standard des Modells | `null` |
| `max_image_size` | längste Bildkante in Pixeln bei der Übergabe an das Modell, `null` = Originalgröße. Die Datei bleibt unverändert | `null` |
| `tone` | genau zwei Begriffe, durch Komma getrennt | `concise,professional` |
| `exiftool_path` | Pfad zu exiftool, `null` sucht im `PATH` | `null` |

Der feste exiftool-Pfad ist nötig, weil darktable beim Start aus dem Finder den `PATH` des Terminals nicht kennt.

## darktable-Integration

Das Lua-Script registriert ein Export-Ziel für JPEG. darktable legt das JPEG im temporären Ordner ab. Je Bild startet das Script `aim.py --json --move-to <Zielordner>` über `io.popen`, liest die Zeilen, die mit `{` beginnen, und überträgt Titel, Beschreibung und Tags auf das Originalbild in der Datenbank. Die JSON-Zeile liest es selbst, weitere Lua-Bibliotheken sind nicht nötig. Unter Windows läuft der Aufruf über eine kurzlebige Batchdatei, damit Umlaute in Pfaden erhalten bleiben (nicht auf Windows getestet).

Den Zielordner wählt der Nutzer im Exportmodul, gespeichert in den darktable-Einstellungen (`ai_metadata/target_dir`). Ohne Zielordner bricht der Export ab, bevor Bilder berechnet werden. Das Verschieben übernimmt `aim.py`, damit Umlaute und belegte Dateinamen auf allen Systemen gleich behandelt werden.

`install.py` erzeugt die produktive Datei aus der Vorlage `darktable/ai_metadata_storage.lua`, setzt die Pfade ein und trägt sie in `luarc` ein. Ist dort schon ein `ai_metadata_storage` eingetragen, ersetzt es die Datei an diesem Ort und sichert die alte als `.bak`. Anleitung: [installation.md](installation.md).

Bei Jannis liegt die produktive Datei unter `~/.config/darktable/lua/cptcapture-lua-scripts/ai_metadata_storage.lua` und wird in `luarc` geladen. Nach Änderungen an der Vorlage überträgt `install.py` sie dorthin.

Stand 2026-12-28 ruft sie `venv/bin/python3` und `aim.py` aus diesem Repo auf. Änderungen an `aim.py` und `aim_config.json` wirken damit sofort auf den darktable-Export. Seit 2026-12-29 ist sie die Fassung mit Zielordner.

## Bekannte Schwächen

| Stelle | Problem |
|---|---|
| Antwort zerlegen | Von mehrzeiligen Beschreibungen und Keyword-Listen bleibt nur die erste Zeile |
| Antwort zerlegen | Fehlt ein Feld in der Antwort, wird „N/A“ ins Bild geschrieben |
| Config | `tone` ohne Komma beendet den ganzen Lauf mit einem Fehler |
| Bildübergabe | EXIF-Drehung wird nicht angewendet, das Modell kann Bilder gedreht sehen |
| Bericht | Modell und Einstellungen fehlen, Läufe sind schlecht vergleichbar |
| Fehler | Kein Exit-Code und kein Fehlereintrag im JSON |
| Lua | Export blockiert die Oberfläche, Pfade sind fest eingetragen |

## Ansatzpunkte für die Weiterentwicklung

- **Festes Antwortformat:** Ollama kann Antworten nach einem JSON-Schema erzwingen. Das ersetzt die Zeilensuche.
- **Weitere Integrationen:** über `--json`, ohne Sonderfälle in `aim.py`.
