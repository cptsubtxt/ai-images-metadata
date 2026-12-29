# Experimente

Frühe Versuche und Referenzcode. Nicht Teil des Produkts, nicht gepflegt.
Die `hello-*`-Skripte und `metadata-checker.py` erwarten ein `test-image.jpg` im Arbeitsverzeichnis (außer `hello-ollama.py`).

| Datei | Inhalt |
|---|---|
| `hello-ollama.py` | Minimaler Textaufruf an Ollama |
| `hello-llava-image.py` | Bildbeschreibung über das `ollama`-Paket |
| `hello-langchain-llava.py` | Bildbeschreibung über LangChain (braucht zusätzlich `ipython`) |
| `metadata-checker.py` | Gibt alle Metadaten eines Bildes aus |
| `kwt.py` | Eigenständiger alternativer Tagger, siehe unten |

## Ideen aus `kwt.py`

Herkunft und Lizenz sind im Code nicht vermerkt; vor einer Veröffentlichung klären.

- drei getrennte Prompts für Headline, Beschreibung und Keywords
- EXIF-Drehung anwenden und Bild vor dem Modellaufruf auf 672 px verkleinern
- bereits verarbeitete Bilder über `IPTC:Writer-Editor` erkennen und überspringen
- Ordner mit `.notag`-Datei auslassen, Unterordner rekursiv verarbeiten
- Änderungsdatum der Datei erhalten (`-P`)
