#!/usr/bin/env python3
"""Esporta il mock-up come SITO STATICO in site/ (Netlify / GitHub Pages).

Cosa produce:
    site/index.html          mockup.html con window.__STATIC__=1
    site/data/stat.json      metriche
    site/data/lemmi.json     indice alfabetico [{id, lemma, ini}]
    site/data/voci/<A-Z>.json  schede per iniziale (caricate su richiesta)
    site/img/<pagina>.jpg    pagine renderizzate dal PDF (DPI/Q sotto)

I rettangoli rossi della voce NON vengono disegnati qui: a ogni scheda si
allega `rettangoli` = {pagina: [[x0,y0,x1,y1] in %]}, e l'UI ci mette
sopra un <svg> (stesso effetto del rendering lato server, zero runtime).

Uso: python3 build_site.py [--dpi 90] [--q 70]
"""
import argparse
import json
import re
import shutil
import time
import unicodedata
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parent
SITE = ROOT / "site"
PDF = ROOT / "data" / "traina_nuovo_vocabolario_siciliano.pdf"
SRC = ROOT / "data" / "voci-strutturate.jsonl"
HTML = ROOT / "mockup" / "mockup.html"


def norm(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


def testa_di(v):
    """Testa stampata da cercare (come testaStampata() nell'UI)."""
    intes = (v.get("intestazione") or "").strip()
    m = re.search(r"[.,:!?]", intes)
    if m and m.start() > 0:
        return intes[:m.start()].strip()
    return intes or v.get("lemma") or ""


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dpi", type=int, default=90)
    ap.add_argument("--q", type=int, default=70, help="qualita' JPEG")
    args = ap.parse_args()
    t0 = time.time()

    voci = []
    with open(SRC, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                voci.append(json.loads(line))
    print(f"voci caricate: {len(voci)} ({time.time() - t0:.0f}s)")

    if SITE.exists():
        shutil.rmtree(SITE)
    (SITE / "data" / "voci").mkdir(parents=True)
    (SITE / "img").mkdir()

    # pagine -> termini da cercare (una volta per pagina)
    per_pagina = {}
    for i, v in enumerate(voci):
        testa = testa_di(v)
        for p in v["pagine"]:
            per_pagina.setdefault(p, []).append((i, testa, v["lemma"]))

    doc = pymupdf.open(str(PDF))
    rettangoli = [{} for _ in voci]
    cache = {}
    n_img = n_hit = 0
    for pagina in range(1, doc.page_count + 1):
        page = doc[pagina - 1]
        pix = page.get_pixmap(dpi=args.dpi, alpha=False)
        (SITE / "img" / f"{pagina}.jpg").write_bytes(
            pix.tobytes("jpeg", jpg_quality=args.q))
        n_img += 1
        for (i, testa, lemma) in per_pagina.get(pagina, []):
            key = (pagina, testa, lemma)
            if key not in cache:
                rects = page.search_for(testa) if testa else []
                if not rects and lemma and lemma != testa:
                    rects = page.search_for(lemma)
                cache[key] = rects
            if cache[key]:
                w, h = page.rect.width, page.rect.height
                rettangoli[i][str(pagina)] = [
                    [round(r.x0 / w * 100, 2), round(r.y0 / h * 100, 2),
                     round(r.x1 / w * 100, 2), round(r.y1 / h * 100, 2)]
                    for r in cache[key][:12]]
                n_hit += 1
        if pagina % 500 == 0:
            print(f"  pagina {pagina}/{doc.page_count} "
                  f"({time.time() - t0:.0f}s)")
    doc.close()

    # export per iniziale + indice + stat
    tot_sensi = sum(len(v["sensi"]) for v in voci)
    tot_rim = sum(len(v["rimandi"]) for v in voci)
    gruppi = {}
    lemmi = []
    for i, v in enumerate(voci, start=1):
        v["id"] = i
        v["rettangoli"] = rettangoli[i - 1]
        ini = (norm(v["lemma"])[:1] or "#").upper()
        if not ini.isascii() or not ini.isalpha():
            ini = "#"
        gruppi.setdefault(ini, {})[str(i)] = v
        lemmi.append({"id": i, "lemma": v["lemma"], "ini": ini,
                      "n": len(v["sensi"]), "r": len(v["rimandi"]),
                      "p": ",".join(map(str, v["pagine"]))})
    for ini, rec in gruppi.items():
        (SITE / "data" / "voci" / f"{ini}.json").write_text(
            json.dumps(rec, ensure_ascii=False), encoding="utf-8")
    (SITE / "data" / "lemmi.json").write_text(
        json.dumps(lemmi, ensure_ascii=False), encoding="utf-8")
    (SITE / "data" / "stat.json").write_text(json.dumps({
        "voci": len(voci), "sensi": tot_sensi, "rimandi": tot_rim,
        "offset": 0,
    }), encoding="utf-8")

    # index.html = mockup.html + flag statico
    html = HTML.read_text(encoding="utf-8")
    html = html.replace("</head>", "<script>window.__STATIC__=1;</script>\n</head>")
    (SITE / "index.html").write_text(html, encoding="utf-8")

    size = sum(f.stat().st_size for f in SITE.rglob("*") if f.is_file())
    print(f"site/ pronto: {len(voci)} voci, {n_img} immagini, "
          f"{n_hit} evidenziate, {size / 1e6:.0f} MB, "
          f"{time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
