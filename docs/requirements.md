# Anforderungen

Stand: 2026-12-27. Beschreibt, was das Projekt leisten soll und was davon heute erfüllt ist. Den Aufbau beschreibt [architecture.md](architecture.md).

## Ziel

Bilder erhalten Metadaten, wie Bildjournalisten sie zur Einordnung und zum Wiederfinden verwenden. Ein Vision-Modell liefert die Inhalte, das Ergebnis steht in Standardfeldern (IPTC/XMP) im Bild und ist damit in jeder Bildverwaltung nutzbar.

Erster Schritt: lokale Ausführung mit Ollama sowie Anbindung an darktable und XnView.

## Status-Legende

- **erfüllt**: umgesetzt und mit einem Lauf bestätigt
- **teilweise**: umgesetzt, aber mit bekannter Lücke
- **ungeprüft**: umgesetzt, Funktion nicht bestätigt
- **offen**: gewünscht, nicht umgesetzt
- **Vorschlag**: noch nicht von Jannis entschieden

## Funktionale Anforderungen

### Metadaten erzeugen

| ID | Anforderung | Status |
|---|---|---|
| F1 | Headline mit höchstens 8 Wörtern | teilweise: steht nur im Prompt, wird nicht geprüft |
| F2 | Beschreibung mit höchstens 300 Zeichen | erfüllt mit deutschem Prompt (42 von 42), nicht technisch erzwungen |
| F3 | Einstellbare Anzahl Keywords | teilweise: Anzahl weicht gelegentlich ab |
| F4 | Modell, Temperatur und Ton über Config einstellbar | erfüllt |
| F5 | Headline, Beschreibung und Keywords auf Deutsch | erfüllt über `"language": "de"`; Artnamen sind auf Deutsch ungenauer |

### Metadaten schreiben

| ID | Anforderung | Status |
|---|---|---|
| F6 | Headline, Beschreibung und Keywords als IPTC und XMP in die JPEG schreiben | erfüllt |
| F7 | Lauf ohne Änderung an Bildern (`--report-only`) | erfüllt |
| F8 | Bericht pro Lauf | erfüllt |
| F9 | Nur brauchbare Ergebnisse schreiben | offen: bei unerwartetem Antwortformat landet „N/A“ im Bild |
| F10 | Vorhandene, von Hand gepflegte Werte schützen | Vorschlag: heute werden sie ersetzt |

### Bedienung und Integration

| ID | Anforderung | Status |
|---|---|---|
| F11 | Kommandozeile für einzelnes Bild oder Ordner, ohne darktable nutzbar | erfüllt (Ordner nicht rekursiv) |
| F12 | Maschinenlesbare Ausgabe (`--json`), eine Zeile pro Bild auf stdout | erfüllt |
| F13 | darktable: Auslösung beim Export als JPEG, fertige JPGs im gewählten Zielordner | erfüllt: am 2026-12-29 über die Oberfläche in darktable 5.6 bestätigt (macOS) |
| F14 | darktable: Titel, Beschreibung und Tags am Originalbild in der Datenbank | teilweise geprüft: Werte kommen im Lua-Script richtig an, in einer echten Bibliothek noch nicht geprüft |
| F15 | XnView: Anbindung | offen: im Repo und in der XnView-Konfiguration nichts vorhanden |

## Nichtfunktionale Anforderungen

| ID | Anforderung | Status |
|---|---|---|
| N1 | Bilder verlassen den Rechner nicht (lokales Modell) | erfüllt |
| N2 | Läuft auf macOS mit Apple Silicon | erfüllt |
| N3 | stdout enthält nur JSON, Logging geht auf stderr | erfüllt |
| N4 | Fehler sind für Aufrufer erkennbar | offen: Exit-Code ist auch bei Fehlern 0 |
| N5 | Oberfläche von darktable bleibt bedienbar | offen: Export blockiert, bis das Modell fertig ist |
| N6 | Automatisierte Tests | teilweise: Antwort-Zerlegung und Bewertung, nicht das Schreiben |
| N7 | Einfache Einrichtung unter macOS und Windows | macOS erfüllt über `install.py`; Windows gebaut, aber nicht auf einem echten Windows getestet |

Zur Laufzeit gibt es noch kein Ziel. Gemessen sind rund 8 s pro Bild mit `gemma4:e4b` und 1280 Pixeln, dazu einmalig das Laden des Modells (ein Lauf mit einem Bild dauerte 43 s).

## Abgrenzung

- Nur JPEG. RAW-Dateien werden vorher exportiert.
- Personen, genaue Orte und Anlässe kann das Modell aus dem Bild allein nicht verlässlich kennen. Es soll sie nicht erfinden.

## Qualität heute

Der aktuelle Ausgangswert mit festen Kriterien steht in [evaluation.md](evaluation.md#ausgangswert-vom-2026-12-27). Die folgende Auswertung älterer Berichte ergänzt ihn.

Auswertung vorhandener Berichte mit je 74 Bildern. Welches Modell die Läufe nutzten, steht nicht in den Berichten.

| Lauf | Beschreibung im Schnitt | über 300 Zeichen | ohne Keywords |
|---|---|---|---|
| 2026-04-06 | 162 Zeichen | 8 von 74 | 20 von 74 |
| 2026-04-07 | 335 Zeichen | 50 von 74 | 0 von 74 |

Inhaltlich fällt bei Stichproben auf:

- Floskeln statt Fakten („captures the majestic“, „serene atmosphere“). Eine Bildunterschrift soll sachlich sagen, was zu sehen ist.
- Unsicheres wird ausformuliert („likely seagulls or gannets“), Unbelegtes behauptet („ancient“).
- Keywords mischen Motiv und Stimmung („Majestic“, „Intimacy“).

## Entschieden

- **Sprache:** Deutsch (2026-12-27).

## Offene Entscheidungen

1. **Felder:** Reichen Headline, Beschreibung und Keywords? Üblich im Bildjournalismus sind auch Ort, Datum, Urheber, Credit und Copyright. Diese kämen aus Kamera, GPS oder Config, nicht aus dem Modell.
2. **Keywords:** Frei oder aus einer festen Liste? Eine Liste macht Suche und Bewertung einheitlicher.
3. **Vorhandene Werte:** ersetzen, ergänzen oder überspringen (F10)?

## Nächster Schritt: Qualität und Modellwahl

Testbilder, Soll-Werte und Kriterien sind als Entwurf in [evaluation.md](evaluation.md) beschrieben. Ablauf:

1. Entwurf freigeben und fehlende Bildarten ergänzen.
2. ~~Auswertung bauen und den heutigen Stand messen.~~ Erledigt am 2026-12-27.
3. ~~Prompt mit einem Modell verbessern, nur anhand der Entwicklungsbilder.~~ Erledigt am 2026-12-27: Form und Sprache gelöst, Falschaussagen nicht.
4. ~~Mehrere Modelle mit demselben Prompt vergleichen, Entscheidung anhand der Kontrollbilder.~~ Gemessen am 2026-12-28: `gemma4:e4b` vor `ministral-3:8b` und dem bisherigen Modell. `gemma4:e4b` mit 1280 Pixeln ist seit dem 2026-12-28 eingestellt.
