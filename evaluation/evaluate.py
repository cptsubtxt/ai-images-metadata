"""Misst die Qualität von aim.py anhand der Soll-Werte. Verändert keine Bilder.

python evaluation/evaluate.py                        # Entwicklungsbilder, 3 Läufe, Modell aus aim_config.json
python evaluation/evaluate.py --model llava          # anderes Modell
python evaluation/evaluate.py --report <datei.jsonl> # vorhandene Messung neu auswerten
"""
import argparse
import json
import logging
import os
import re
import statistics
import sys
import time
import unicodedata
from datetime import datetime

HIER = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HIER)
sys.path.insert(0, ROOT)

import aim  # noqa: E402

BILDER = os.path.join(ROOT, "test-images")
SOLL_DATEI = os.path.join(BILDER, "soll-werte.json")
ERGEBNISSE = os.path.join(HIER, "results")

MAX_HEADLINE_WOERTER = 8
MAX_BESCHREIBUNG = 300
MAX_KEYWORD_BYTES = 64  # IPTC-Grenze

# Treffer ab Wortanfang
FLOSKELN = [
    "majestät", "atemberaubend", "idyll", "malerisch", "stimmungsvoll", "friedlich", "harmoni", "zeitlos",
    "beeindruckend", "wunderschön", "faszinierend", "atmosphäre", "ruhe und", "fängt", "eingefangen", "bezaubernd",
    "captur", "seren", "majestic", "stunning", "breathtaking", "atmosphere", "timeless", "tranquil", "picturesque",
    "evok", "showcas", "beautiful", "striking", "awe-inspiring",
]
EINLEITUNG = re.compile(
    r"\s*((this|the) (\S+ )?(image|photo|photograph|picture|scene)\b|(das|dieses|ein) (\S+ )?(bild|foto)\b|(auf|in) (dem|diesem) (bild|foto)\b)", re.I)
DEUTSCH = set("der die das und ein eine einer einem einen ist sind auf im in mit von vor zu zum zur am an den dem des bei über unter neben".split())
ENGLISCH = set("the a an and is are of on in with from to at by its their this that over under near".split())


def norm(text):
    return unicodedata.normalize("NFC", text)


def trifft(begriff, text):
    """Begriff ab Wortanfang; ein = am Ende verlangt das ganze Wort."""
    begriff = norm(begriff)
    ganz = begriff.endswith("=")
    muster = r"\b" + re.escape(begriff.rstrip("=")) + (r"\b" if ganz else "")
    return re.search(muster, norm(text), re.I) is not None


def ist_deutsch(text):
    woerter = re.findall(r"\w+", norm(text).lower())
    de = sum(w in DEUTSCH for w in woerter)
    return de > sum(w in ENGLISCH for w in woerter)


def bewerte(ergebnis, soll, keyword_anzahl):
    """Bewertet ein Ergebnis {headline, description, keywords}; None bedeutet: keine Antwort."""
    if ergebnis is None:
        return {"pflicht": 0.0, "bonus": 0.0, "falsch": [], "formfehler": ["keine_antwort"],
                "floskeln": [], "einleitung": False, "deutsch": False}
    headline, beschreibung, keywords = ergebnis["headline"], ergebnis["description"], ergebnis["keywords"]
    text = "\n".join([headline, beschreibung, ", ".join(keywords)])

    def anteil(gruppen):
        return sum(any(trifft(b, text) for b in g) for g in gruppen) / len(gruppen) if gruppen else None

    form = []
    if headline in ("", "N/A") or beschreibung in ("", "N/A") or not keywords:
        form.append("feld_fehlt")
    if len(headline.split()) > MAX_HEADLINE_WOERTER:
        form.append("headline_lang")
    if len(beschreibung) > MAX_BESCHREIBUNG:
        form.append("beschreibung_lang")
    if len(keywords) != keyword_anzahl:
        form.append("keyword_anzahl")
    if len({k.lower() for k in keywords}) != len(keywords):
        form.append("keyword_doppelt")
    if any(len(k.encode("utf-8")) > MAX_KEYWORD_BYTES for k in keywords):
        form.append("keyword_lang")

    return {
        "pflicht": anteil(soll["pflicht"]),
        "bonus": anteil(soll["bonus"]),
        "falsch": [b.rstrip("=") for b in soll["verboten"] if trifft(b, text)],
        "formfehler": form,
        "floskeln": [f for f in FLOSKELN if trifft(f, text)],
        "einleitung": EINLEITUNG.match(beschreibung) is not None,
        "deutsch": ist_deutsch(headline + "\n" + beschreibung),
    }


def laufzeit(zeilen):
    """Median des ersten Laufs. Ollama merkt sich die Bildkodierung, spätere Läufe sind daher zu schnell."""
    return statistics.median(z["sekunden"] for z in zeilen if z["lauf"] == 1)


def messen(config, bilder, laeufe, ziel):
    prompt = aim.build_prompt(config)
    with open(ziel, "w", encoding="utf-8") as f:
        def schreibe(zeile):
            f.write(json.dumps(zeile, ensure_ascii=False) + "\n")
            f.flush()

        schreibe({"modell": config["model"], "temperatur": config["temperature"], "keywords": config["keyword_count"], "sprache": config["language"], "denken": config["thinking"], "max_kante": config["max_image_size"],
                  "prompt": prompt, "start": datetime.now().isoformat(timespec="seconds")})
        # Aufwärmen, damit das Laden des Modells nicht in die Laufzeit eingeht. Mit dem letzten
        # Bild, denn eine direkte Wiederholung käme aus dem Cache und wäre zu schnell.
        aim.get_ollama_response(os.path.join(BILDER, bilder[-1]["datei"]), prompt, config["temperature"], config["model"], config["thinking"], config["max_image_size"])
        for lauf in range(1, laeufe + 1):
            for bild in bilder:
                start = time.monotonic()
                roh = aim.get_ollama_response(os.path.join(BILDER, bild["datei"]), prompt, config["temperature"], config["model"], config["thinking"], config["max_image_size"])
                zeile = {"datei": bild["datei"], "lauf": lauf, "sekunden": round(time.monotonic() - start, 2), "roh": roh}
                schreibe(zeile)
                print(f"Lauf {lauf}/{laeufe} {bild['datei']} {zeile['sekunden']} s", file=sys.stderr, flush=True)


def bericht(pfad, soll):
    with open(pfad, encoding="utf-8") as f:
        kopf, *zeilen = [json.loads(z) for z in f]
    if not zeilen:
        sys.exit("Die Messung enthält keine Ergebnisse.")
    paare = []
    for z in zeilen:
        e = None
        if z["roh"]:
            h, d, k = aim.parse_response(z["roh"])
            e = {"headline": h, "description": d, "keywords": k}
        paare.append((z, e, bewerte(e, soll[z["datei"]], kopf["keywords"])))
    n = len(paare)
    b = [p[2] for p in paare]
    quote = lambda anzahl: f"{anzahl} von {n} ({100 * anzahl / n:.0f} %)"
    mittel = lambda feld: f"{100 * statistics.mean(x[feld] for x in b if x[feld] is not None):.0f} %"
    formzahl = lambda name: quote(sum(name in x["formfehler"] for x in b))
    out = [
        f"# Messung {os.path.basename(pfad)}", "",
        f"Modell `{kopf['modell']}`, Temperatur {kopf['temperatur']}, {len({z['datei'] for z in zeilen})} Bilder, {n} Ausgaben", "",
        "| Kriterium | Ergebnis |", "|---|---|",
        f"| Ausgaben mit bekannter Falschaussage | {quote(sum(bool(x['falsch']) for x in b))} |",
        f"| Pflichtfakten genannt | {mittel('pflicht')} |",
        f"| Bonusangaben genannt | {mittel('bonus')} |",
        f"| Text auf Deutsch | {quote(sum(x['deutsch'] for x in b))} |",
        f"| Form vollständig eingehalten | {quote(sum(not x['formfehler'] for x in b))} |",
        f"| – keine Antwort | {formzahl('keine_antwort')} |",
        f"| – Feld fehlt | {formzahl('feld_fehlt')} |",
        f"| – Headline über {MAX_HEADLINE_WOERTER} Wörter | {formzahl('headline_lang')} |",
        f"| – Beschreibung über {MAX_BESCHREIBUNG} Zeichen | {formzahl('beschreibung_lang')} |",
        f"| – falsche Keyword-Anzahl | {formzahl('keyword_anzahl')} |",
        f"| – doppelte Keywords | {formzahl('keyword_doppelt')} |",
        f"| – Keyword über {MAX_KEYWORD_BYTES} Byte | {formzahl('keyword_lang')} |",
        f"| Mit Floskeln | {quote(sum(bool(x['floskeln']) for x in b))} |",
        f"| Einleitung wie „Das Bild zeigt“ | {quote(sum(x['einleitung'] for x in b))} |",
        f"| Laufzeit pro Bild, Median im ersten Lauf | {laufzeit(zeilen):.1f} s |",
        "", "## Ausgaben", "",
    ]
    for z, e, x in sorted(paare, key=lambda p: (p[0]["datei"], p[0]["lauf"])):
        prozent = "–" if x["pflicht"] is None else f"{100 * x['pflicht']:.0f} %"
        out.append(f"### {z['datei']}, Lauf {z['lauf']}\n\nSoll: {soll[z['datei']]['motiv']}\n")
        if e:
            out.append(f"- **{e['headline']}**\n- {e['description']}\n- {', '.join(e['keywords'])}")
        out.append(f"- Pflicht {prozent} · falsch: {', '.join(x['falsch']) or '–'} · Form: {', '.join(x['formfehler']) or 'ok'}\n")
    ziel = os.path.splitext(pfad)[0] + ".md"
    with open(ziel, "w", encoding="utf-8") as f:
        f.write("\n".join(out))
    print("\n".join(out[:out.index("## Ausgaben")]))
    print(f"Bericht: {ziel}")


def main():
    p = argparse.ArgumentParser(description="Misst die Qualität von aim.py anhand der Soll-Werte.")
    p.add_argument("--model", help="Modell statt des Werts aus aim_config.json")
    p.add_argument("--runs", type=int, default=3, help="Läufe pro Bild")
    p.add_argument("--teil", choices=["entwicklung", "kontrolle"], default="entwicklung",
                   help="kontrolle nur für die abschließende Bewertung verwenden")
    p.add_argument("--max-size", type=int, help="längste Bildkante in Pixeln statt des Werts aus aim_config.json")
    p.add_argument("--limit", type=int, help="nur die ersten N Bilder (zum Ausprobieren)")
    p.add_argument("--report", help="vorhandene .jsonl-Datei neu auswerten, ohne Modell")
    a = p.parse_args()
    logging.basicConfig(level=logging.WARNING)

    with open(SOLL_DATEI, encoding="utf-8") as f:
        bilder = json.load(f)["bilder"]
    soll = {b["datei"]: b for b in bilder}
    ziel = a.report
    if not ziel:
        config = aim.load_config()
        if a.model:
            config["model"] = a.model
        if a.max_size:
            config["max_image_size"] = a.max_size
        os.makedirs(ERGEBNISSE, exist_ok=True)
        name = re.sub(r"[^\w.]+", "-", config["model"])
        ziel = os.path.join(ERGEBNISSE, f"{datetime.now():%Y%m%d-%H%M%S}-{name}-{a.teil}.jsonl")
        messen(config, [b for b in bilder if b["teil"] == a.teil][:a.limit], a.runs, ziel)
    bericht(ziel, soll)


if __name__ == "__main__":
    main()
