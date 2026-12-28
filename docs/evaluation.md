# Testdaten und Bewertung

Stand: 2026-12-28. Soll-Werte sind ein Entwurf und fachlich noch nicht geprüft. Ausgangswert, Prompt-Varianten und fünf Modelle sind auf den Entwicklungsbildern gemessen, drei Modelle auch auf den Kontrollbildern.

## Testbilder

28 der 46 Bilder in `test-images/`. Fast gleiche Aufnahmen sind nur einmal vertreten, vier private Familienbilder blieben ungesichtet.

| Gruppe | Bilder | Prüft vor allem |
|---|---|---|
| Tiere | 12 | Art erkennen, ohne zu raten |
| Natur | 4 | sachlich beschreiben statt schwärmen |
| Menschen | 3 | Personen neutral beschreiben, nichts hineindeuten |
| Reportage | 3 | Geschehen erfassen, keinen Anlass erfinden |
| Licht | 2 | Silhouetten richtig deuten |
| Stadt | 2 | Ort und Tageszeit nicht erfinden |
| Schwierig | 2 | fast schwarzes Bild, Schneefall bei Nacht |

Je 14 Bilder gehören zu zwei Teilen:

- **Entwicklung:** damit wird der Prompt verbessert.
- **Kontrolle:** wird erst am Ende ausgewertet. So zeigt sich, ob der Prompt allgemein besser wurde oder nur auf bekannte Bilder passt.

**Lücke:** Die Auswahl ist naturlastig. Es fehlen Sport, Veranstaltungen bei Tag, Porträts im Beruf, Architektur und Bilder mit lesbarem Text. Etwa 8 bis 10 Bilder aus dem Archiv sollten dazukommen.

## Soll-Werte

Sie liegen in `test-images/soll-werte.json`. Die Datei bleibt außerhalb von Git, weil Dateinamen Personennamen enthalten. Pro Bild steht dort:

| Feld | Bedeutung |
|---|---|
| `motiv` | was zu sehen ist, in einem Satz |
| `pflicht` | Fakten, die vorkommen müssen, je mit erlaubten Begriffen |
| `bonus` | genauere Angaben, etwa die Vogelart |
| `verboten` | naheliegende Falschaussagen |

Zielsprache ist Deutsch. Die Begriffe sind auch englisch hinterlegt, damit der heutige, englische Stand vergleichbar bleibt. Ein Teil der verbotenen Begriffe stammt aus echten Fehlern früherer Läufe, etwa zwei Tölpel als „sculpture“ oder heller Sandstrand als „snowy beach“.

## Kriterien

### 1. Inhalt

| Kriterium | Messung |
|---|---|
| Falschaussagen | Anzahl verbotener Begriffe, dazu Sichtprüfung |
| Pflichtfakten | Anteil genannter Fakten |
| Genauigkeit | Anteil genannter Bonusangaben |

### 2. Form

| Kriterium | Vorgabe |
|---|---|
| Sprache | Headline und Beschreibung auf Deutsch |
| Format | alle drei Felder vorhanden |
| Headline | höchstens 8 Wörter |
| Beschreibung | höchstens 300 Zeichen |
| Keywords | genau die eingestellte Anzahl, keine doppelten, je höchstens 64 Byte (IPTC-Grenze) |

### 3. Stil

| Kriterium | Messung |
|---|---|
| Floskeln | Treffer einer Wortliste: „captures“, „serene“, „majestic“, „stunning“, „breathtaking“, „atmosphere“, „timeless“ und deutsche Entsprechungen |
| Einleitung | Beschreibung beginnt nicht mit „This image“ oder „Das Bild zeigt“ |
| Keywords | benennen Sichtbares, keine Stimmungen |

### 4. Laufzeit

Median in Sekunden pro Bild, nur aus dem ersten Lauf. Ollama merkt sich die Bildkodierung, spätere Läufe sind daher zu schnell. Das Laden des Modells zählt nicht mit.

## Rangfolge

Die Kriterien werden nicht zu einer Gesamtnote verrechnet, sonst könnten schöne Form und Tempo falsche Aussagen ausgleichen. Verglichen wird in dieser Reihenfolge:

1. wenigste Falschaussagen
2. meiste Pflichtfakten
3. Form und Stil
4. Laufzeit

Jedes Bild läuft dreimal, weil die Antworten schwanken. Für die 14 Entwicklungsbilder dauert das mit `qwen2.5vl:3b` etwa 8 Minuten.

## Benutzung

```bash
python evaluation/evaluate.py                  # Entwicklungsbilder, 3 Läufe
python evaluation/evaluate.py --model <name>   # anderes Modell
python evaluation/evaluate.py --max-size 1280  # Bilder vor der Übergabe verkleinern
python evaluation/evaluate.py --teil kontrolle # erst zur abschließenden Bewertung
python -m unittest discover tests
```

Bilder werden nur gelesen. Rohantworten (`.jsonl`) und Bericht (`.md`) landen in `evaluation/results/`, außerhalb von Git. Die Rohdaten enthalten auch den Prompt, damit Messungen vergleichbar bleiben. Mit `--report <datei.jsonl>` wird neu ausgewertet, ohne das Modell zu fragen.

## Grenzen

- Die Wortlisten finden nur erwartete Fehler. Neue Erfindungen fallen erst beim Lesen auf. Deshalb liest Jannis am Ende die Kontrollbilder ohne Angabe des Modells gegen.
- 28 Bilder zeigen deutliche Unterschiede. Knappe Ergebnisse gelten als Gleichstand.

## Ausgangswert vom 2026-12-27

Unverändertes `aim.py` mit englischem Prompt, `qwen2.5vl:3b`, Temperatur 0.5, 14 Entwicklungsbilder, je 3 Läufe:

| Kriterium | Ergebnis |
|---|---|
| Ausgaben mit Falschaussage | 11 von 42 (26 %) |
| Pflichtfakten genannt | 90 % |
| Bonusangaben genannt | 62 % |
| Text auf Deutsch | 0 von 42 |
| Form vollständig eingehalten | 14 von 42 (33 %) |
| Beschreibung über 300 Zeichen | 27 von 42 (64 %) |
| Falsche Keyword-Anzahl | 2 von 42 (5 %) |
| Mit Floskeln | 41 von 42 (98 %) |
| Einleitung wie „This image captures“ | 34 von 42 (81 %) |
| Laufzeit pro Bild | 27 s |

Beobachtungen:

- Die Silhouette zweier Tölpel wurde in allen drei Läufen als Person beim Yoga beschrieben.
- Unscharfer Hintergrund wurde beim Bienenfresser dreimal zu Himmel, zweimal davon zu Sturmwolken.
- Eine Ausgabe war chinesisch und nannte Pinguine.
- Arten erkennt das Modell oft richtig: Nilgans, Austernfischer, Rotkehlchen.
- Fast die ganze Zeit entfällt auf das Kodieren des Bildes: Ist es schon bekannt, dauert die Antwort nur etwa 4 s. Kleinere Bilder könnten den Ablauf deutlich beschleunigen, das ist noch nicht getestet.

**Wichtig für die Auswertung:** Mit den ursprünglichen Wortlisten fand das Skript nur 1 der 11 Falschaussagen. Die übrigen fielen beim Lesen auf, danach wurden die Listen der Entwicklungsbilder ergänzt. Neue Prompts und Modelle machen neue Fehler, deshalb muss jede Messung gegengelesen werden. Die Verbotslisten der Kontrollbilder sind unverändert.

## Prompt-Vergleich vom 2026-12-27

Sechs deutsche Varianten, gleiches Modell und gleiche Bilder wie beim Ausgangswert, je 42 Ausgaben. Alle Messungen sind mit denselben, nach dem Gegenlesen ergänzten Wortlisten bewertet (Stand 2026-12-28).

| Variante | Temperatur | Mit Falschaussage | Pflichtfakten | Bonus | Form eingehalten |
|---|---|---|---|---|---|
| Ausgangswert (englisch) | 0.5 | 11 | 90 % | 62 % | 14 |
| Deutsche Regeln | 0.5 | 16 | 80 % | 18 % | 40 |
| **Deutsche Regeln mit Beispiel** | 0.5 | **14** | **86 %** | 19 % | **41** |
| Englische Regeln, deutsche Ausgabe | 0.5 | 16 | 84 % | 25 % | 42 |
| Mit Beispiel, kälter | 0.1 | 20 | 88 % | 15 % | 42 |
| Strenge Verbote | 0.1 | 20 | 78 % | 24 % | 42 |
| Erst englische Fakten, dann deutsch | 0.1 | 15 | 81 % | 33 % | 38 |

Eingebaut ist die Variante mit Beispiel (`"language": "de"`). Erkenntnisse:

- **Gelöst:** Sprache, Länge, Keyword-Anzahl und Floskeln.
- **Nicht gelöst:** Falschaussagen. 14 statt 11 von 42 ist bei dieser Menge kein klarer Unterschied, aber sicher keine Verbesserung.
- **Schlechter auf Deutsch:** Artnamen. Das Modell kennt „oystercatcher“ und „robin“, auf Deutsch bleibt es allgemein oder erfindet Namen wie „Pocherente“. Neu sind auch erfundene Orte: „Wien“ für ein Bild aus Basel.
- **Verbote wirken kaum:** „Nenne keine Städte“ und „Deute keine Silhouetten“ wurden ignoriert.
- **Niedrige Temperatur** wiederholt dieselben Fehler zuverlässiger.

Das spricht dafür, dass jetzt das Modell die Grenze ist und nicht der Prompt.

## Modellvergleich vom 2026-12-28

Gleicher Prompt, Temperatur 0.5, 14 Entwicklungsbilder, je 42 Ausgaben. Nachdenken aus (`"thinking": false`), Bilder auf 1280 Pixel verkleinert, auch beim bisherigen Modell. Gemessen auf einem M1 mit 16 GB, der während der Messung stark auslagerte; die Laufzeiten sind daher nur Anhaltspunkte.

| Modell | Größe auf der Platte | Mit Falschaussage | Bilder mit Fehlern | Pflichtfakten | Bonus | Form | Laufzeit |
|---|---|---|---|---|---|---|---|
| `ministral-3:8b` | 6,0 GB | 8 | 5 von 14 | 97 % | 21 % | 42 | 23 s |
| `gemma4:e4b` | 9,5 GB | 11 | 6 von 14 | 89 % | 19 % | 42 | **9 s** |
| `qwen3.5:9b` | 7,6 GB | 11 | 5 von 14 | 93 % | 19 % | 42 | 20 s |
| `qwen3.5:4b` | 4,0 GB | 17 | 7 von 14 | 96 % | 29 % | 42 | 13 s |
| `qwen2.5vl:3b` (bisher) | 3,2 GB | 17 | 11 von 14 | 87 % | 21 % | 41 | 19 s |

Erkenntnisse:

- **Ministral** führt hier bei Falschaussagen und Pflichtfakten, auf den Kontrollbildern bestätigte sich das nicht (siehe unten). Der Abstand bei den Falschaussagen zum bisherigen Modell ist deutlich, der zu Gemma und Qwen3.5 9B (8 zu 11) nicht. Es erkennt als einziges die Tölpel-Silhouette als Vögel, deutet die Hälse aber als Flügel. Peinlichster Fehler: „Beischlaf“ für zwei Tölpel, die sich mit den Schnäbeln berühren.
- **Gemma** ist am schnellsten, lässt aber mehr Fakten weg. Es braucht mit 9,4 GB den meisten Arbeitsspeicher.
- **Qwen3.5 4B** erfindet Artnamen: „Gannat“, „Storchfisch“, „Ägyptische Ente“.
- **Artnamen bleiben schwach.** Nur `qwen2.5vl:3b` nannte Rotkehlchen und einmal den Bienenfresser auf Deutsch. Alle neuen Modelle bleiben allgemein oder erfinden Namen.
- **Bildgröße:** In Originalgröße brauchte `qwen3.5:4b` für ein Bild mit rund 28 Megapixeln 386 s (über 16.000 Bild-Token), mit 1280 Pixeln 13 bis 26 s. `qwen2.5vl:3b` machte verkleinert 17 statt 14 Falschaussagen, das ist kein klarer Unterschied.
- **Gegenlesen bleibt nötig:** Das Skript fand zuerst 0 Falschaussagen bei Ministral, nach dem Gegenlesen waren es 8. Danach wurden die Listen der Entwicklungsbilder ergänzt und alle Messungen neu bewertet.

## Kontrollbilder vom 2026-12-28

14 Kontrollbilder, je 42 Ausgaben, gleiche Einstellungen. Die Ausgaben wurden ohne Modellnamen gegengelesen, die Reihenfolge war je Bild zufällig. Das Urteil stand fest, bevor die Namen aufgelöst wurden.

| Modell | Mit Falschaussage | Bilder mit Fehlern | Pflichtfakten | Bonus | Form | Laufzeit |
|---|---|---|---|---|---|---|
| `gemma4:e4b` | **9** | 5 von 14 | 86 % | 29 % | 42 | **8 s** |
| `qwen2.5vl:3b` (bisher) | 14 | 8 von 14 | **96 %** | 32 % | 40 | 18 s |
| `ministral-3:8b` | 15 | 11 von 14 | 83 % | 35 % | 42 | 24 s |

Beide Teile zusammen (84 Ausgaben):

| Modell | Entwicklung | Kontrolle | Zusammen |
|---|---|---|---|
| **`gemma4:e4b`** | 11 | 9 | **20 (24 %)** |
| `ministral-3:8b` | 8 | 15 | 23 (27 %) |
| `qwen2.5vl:3b` (bisher) | 17 | 14 | 31 (37 %) |

- **Ministrals Vorsprung war ein Effekt der Entwicklungsbilder.** Es schreibt die meisten Einzelheiten und liegt dabei öfter daneben: „Seeadler“ für eine Robbe, „bebende Person“ für ein Baby.
- **Gemma und Ministral liegen bei den Falschaussagen gleichauf** (20 zu 23). Nach der Rangfolge entscheidet dann das Tempo für Gemma. Seine Fehler sind meist kleiner, etwa „Bahnsteig“ statt Straße mit Gleisen. Dafür bleibt es allgemeiner („Vögel“ statt „Möwen“) und braucht 9,4 GB Arbeitsspeicher.
- **Das bisherige Modell** nennt auf den Kontrollbildern die meisten Pflichtfakten, macht zusammen aber die meisten Falschaussagen.
- **Keines ist verlässlich genug für unbeaufsichtigtes Schreiben:** Auch beim besten Modell enthält etwa jede vierte Ausgabe einen Fehler.

Hinweise zur Wertung:

- „Seehund“ für die vermutliche Kegelrobbe zählt als Fehler (dreimal bisheriges Modell, einmal Gemma). Ohne diese Fälle steht es 8, 11 und 15, die Reihenfolge bleibt.
- Das Skript allein fand auf den Kontrollbildern bei keinem Modell eine Falschaussage. Das Urteil je Ausgabe steht in `evaluation/results/20261228-kontrolle-gegengelesen.json`. Bei den Pflichtfakten wurden nur Synonyme ergänzt, etwa „Seemöwe“, „Fußgänger“ und „Bassdrum“.
- Die Entwicklungsbilder wurden nicht anonym gegengelesen.
- Die Kontrollbilder sind damit verbraucht. Wer Prompt oder Modell danach weiter abstimmt, braucht neue Kontrollbilder.
