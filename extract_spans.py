#!/usr/bin/env python3
"""Estrattore Traina: PDF con text layer (1 colonna) -> JSONL di righe.

Adattamento a colonna singola di extract_spans.py (GDLI): nessun gutter da
cercare, tutte gli span della pagina formano l'unica colonna. Il folio in
fondo (numero centrato, y0 > 520) viene separato dalle righe di corpo e
registrato nel campo `folio` (verifica: deve coincidere con il numero di
pagina PDF; in questo e-book coincide sempre).

Niente OCR: si usa il text layer gia' presente, con font e coordinate
degli span (PyMuPDF). Il segnale di testa di voce (tarato su 40 pagine
campione: x0 65 vs 51, bold 98,4%) viene solo registrato, non usato qui.

Uso:
    python3 extract_spans.py data/traina_nuovo_vocabolario_siciliano.pdf \
        --volumes volumes.json > data/pagine.jsonl

Output: un record JSON per pagina:
    {"volume": 1, "seq": 1200, "pagina": 1200, "file": "...",
     "colonne": [[{"testo","bold","italic","y0","x0","x1","size","span"}, ...]],
     "testo": "...", "folio": 1200, "lemmi_candidati": [...], "caratteri": N}
"""
import argparse
import json
import re
import sys
from pathlib import Path

import pymupdf

FOLIO_RE = re.compile(r"^\d{1,4}$")


def spans_pagina(page):
    """Span di testo con bbox, font e bbox della riga che li contiene."""
    out = []
    for block in page.get_text("dict")["blocks"]:
        if block.get("type") != 0:
            continue
        for line in block["lines"]:
            lb = line["bbox"]
            for span in line["spans"]:
                if span["text"].strip():
                    out.append({
                        "testo": span["text"],
                        "x0": span["bbox"][0], "y0": span["bbox"][1],
                        "x1": span["bbox"][2], "y1": span["bbox"][3],
                        "lx0": lb[0], "lx1": lb[2],
                        "font": span["font"], "size": span["size"],
                    })
    return out


def righe_da_spans(spans):
    """Raggruppa gli span in righe (centro y vicino), ordinate, con spazi se serve.

    Il raggruppamento va fatto sul CENTRO (y0+y1)/2, non su y0: nel testo di
    Traina le parole in maiuscolo (rimandi, locuzioni) sono a corpo 10,4 contro
    14 del resto, quindi hanno y0 piu' basso di 3,2 pt pur appartenendo alla
    stessa riga visiva (con la soglia su y0 finivano come righe separate e
    l'ordine di lettura si rompeva). Interlinea reale 16,1 pt -> tolleranza 6.
    """
    # gli span hanno y0/y1 dal text layer: centro visivo della riga
    def c_y(s):
        return (s["y0"] + s["y1"]) / 2
    righe = []
    for s in sorted(spans, key=lambda s: (c_y(s), s["x0"])):
        if righe and abs(c_y(s) - righe[-1][0]["_cy"]) < 6:
            righe[-1].append(s)
        else:
            s = dict(s)
            s["_cy"] = c_y(s)
            righe.append([s])
    out = []
    for riga in righe:
        riga.sort(key=lambda s: s["x0"])
        pezzi = []
        for s in riga:
            if pezzi:
                prev = pezzi[-1]
                gap = s["x0"] - prev["x1"]
                if (gap > 0.15 * s["size"] and not prev["testo"].endswith(" ")
                        and not s["testo"].startswith(" ")):
                    pezzi.append(" ")
            pezzi.append(s)
        out.append({
            "testo": "".join(p["testo"] if isinstance(p, dict) else p
                             for p in pezzi).strip(),
            "bold": any("Bold" in s["font"] for s in riga),
            "italic": any(("Italic" in s["font"] or "Oblique" in s["font"])
                          for s in riga),
            "y0": round(min(s["y0"] for s in riga), 1),
            "x0": round(min(s["x0"] for s in riga), 1),
            "x1": round(max(s["x1"] for s in riga), 1),
            "size": round(max(s["size"] for s in riga), 1),
            "span": [{"testo": s["testo"], "font": s["font"],
                      "x0": round(s["x0"], 1)} for s in riga],
        })
    return [r for r in out if r["testo"]]


def lemmi_candidati(righe):
    """Righe con primo span bold: candidati inizio-voce (segno accessorio)."""
    return [r["span"][0]["testo"].split(".")[0].strip(" ,.;:")
            for r in righe
            if r["span"] and "Bold" in r["span"][0]["font"]
            and len(r["span"][0]["testo"].strip()) > 2]


def estrai(pdf_path, volume=None, footer_y0=520.0):
    doc = pymupdf.open(pdf_path)
    record = []
    for i, page in enumerate(doc, start=1):
        spans = spans_pagina(page)
        righe = righe_da_spans(spans)
        folio = None
        corpo = []
        for r in righe:
            # folio: numero centrato in fondo (in questo e-book = pagina PDF)
            if r["y0"] > footer_y0 and FOLIO_RE.match(r["testo"]):
                folio = int(r["testo"])
                continue
            corpo.append(r)
        testo = "\n".join(r["testo"] for r in corpo)
        record.append({
            "volume": volume, "seq": i, "pagina": i,
            "file": str(pdf_path),
            "colonne": [[{"testo": r["testo"], "bold": r["bold"],
                          "italic": r["italic"], "y0": r["y0"], "x0": r["x0"],
                          "x1": r["x1"], "size": r["size"], "span": r["span"]}
                         for r in corpo]],
            "testo": testo,
            "folio": folio,
            "lemmi_candidati": lemmi_candidati(corpo),
            "caratteri": len(testo),
        })
    doc.close()
    return record


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("input", help="PDF singolo")
    ap.add_argument("--volumes", help="volumes.json: volume e soglie")
    ap.add_argument("--volume", type=int, default=1)
    args = ap.parse_args()

    footer_y0 = 520.0
    volume = args.volume
    if args.volumes:
        cfg = json.loads(Path(args.volumes).read_text(encoding="utf-8"))
        v = next((x for x in cfg["volumi"] if x["volume"] == volume), None)
        if v:
            footer_y0 = float(v.get("footer_y0", 520))
    for rec in estrai(args.input, volume, footer_y0):
        print(json.dumps(rec, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
