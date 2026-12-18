#!/usr/bin/env python3
"""Esporta il mock-up come SITO STATICO in site/ (Netlify / GitHub Pages).

Cosa produce:
    site/index.html          mockup.html con window.__STATIC__=1
    site/data/stat.json      metriche (+ pw/ph delle pagine)
    site/data/lemmi.json     indice alfabetico [{id, lemma, ini, n, r, p, c}]
    site/data/voci/<A-Z>.json  schede per iniziale (caricate su richiesta)
    site/img/<pagina>.jpg    pagine renderizzate dal PDF (DPI/Q sotto)
    site/robots.txt          allow-all + sitemap
    site/sitemap.xml         solo la home (SPA con router ad hash)

I rettangoli rossi della voce NON vengono disegnati qui: a ogni scheda si
allega `rettangoli` = {pagina: [[x0,y0,x1,y1] in %]}, e l'UI ci mette
sopra un <svg> (stesso effetto del rendering lato server, zero runtime).

URL del sito: variabile d'ambiente SITE_URL (default = GitHub Pages);
Netlify la sovrascrive in netlify.toml, cosi' canonical, Open Graph,
JSON-LD e sitemap di ogni deploy puntano al proprio dominio.

Uso: python3 build_site.py [--dpi 90] [--q 70] [--skip-img]
"""
import argparse
import datetime
import json
import os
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
SITE_URL = (os.environ.get("SITE_URL")
            or "https://tartarbyte.github.io/Dizionario-Siciliano-Italiano-Traina/"
            ).rstrip("/") + "/"
GH_PAGES_URL = "https://tartarbyte.github.io/Dizionario-Siciliano-Italiano-Traina/"
NETLIFY_URL = "https://traina-vocabolario-siciliano-italiano.netlify.app/"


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


def classe(pos):
    """Categoria grammaticale grezza per il filtro dell'indice.

    s=sostantivo, v=verbo, a=aggettivo, r=avverbio, o=altro/non classificato.
    """
    p = (pos or "").strip().lower()
    if p.startswith("s."):
        return "s"
    if p.startswith("v.") or p.startswith("verb"):
        return "v"
    if p.startswith("add") or p.startswith("agg"):
        return "a"
    if p.startswith("avv"):
        return "r"
    return "o"


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dpi", type=int, default=90)
    ap.add_argument("--q", type=int, default=70, help="qualita' JPEG")
    ap.add_argument("--skip-img", action="store_true",
                    help="riusa le immagini gia' presenti in site/img "
                         "(solo sviluppo: non rigenera i rettangoli rossi)")
    args = ap.parse_args()
    t0 = time.time()

    voci = []
    with open(SRC, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                voci.append(json.loads(line))
    print(f"voci caricate: {len(voci)} ({time.time() - t0:.0f}s)")

    img_ok = args.skip_img and (SITE / "img").is_dir() \
        and any((SITE / "img").iterdir())
    if SITE.exists():
        if img_ok:
            shutil.rmtree(SITE / "data", ignore_errors=True)
            for extra in ("index.html", "robots.txt", "sitemap.xml"):
                (SITE / extra).unlink(missing_ok=True)
        else:
            shutil.rmtree(SITE)
    (SITE / "data" / "voci").mkdir(parents=True)
    (SITE / "img").mkdir(exist_ok=True)

    # pagine -> termini da cercare (una volta per pagina)
    per_pagina = {}
    for i, v in enumerate(voci):
        testa = testa_di(v)
        for p in v["pagine"]:
            per_pagina.setdefault(p, []).append((i, testa, v["lemma"]))

    doc = pymupdf.open(str(PDF))
    pw, ph = round(doc[0].rect.width), round(doc[0].rect.height)
    rettangoli = [{} for _ in voci]
    cache = {}
    n_img = n_hit = 0
    for pagina in range(1, doc.page_count + 1):
        page = doc[pagina - 1]
        if img_ok:
            if pagina == 1:
                print("  --skip-img: render e rettangoli omessi "
                      "(site/img riusato: nessun evidenziato rosso)")
            n_img += 1
            continue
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
                      "p": ",".join(map(str, v["pagine"])),
                      "c": classe(v.get("pos"))})
    for ini, rec in gruppi.items():
        (SITE / "data" / "voci" / f"{ini}.json").write_text(
            json.dumps(rec, ensure_ascii=False), encoding="utf-8")
    (SITE / "data" / "lemmi.json").write_text(
        json.dumps(lemmi, ensure_ascii=False), encoding="utf-8")
    (SITE / "data" / "stat.json").write_text(json.dumps({
        "voci": len(voci), "sensi": tot_sensi, "rimandi": tot_rim,
        "offset": 0, "pw": pw, "ph": ph,
    }), encoding="utf-8")

    # robots.txt + sitemap.xml (SPA con router ad hash: l'unico URL
    # indicizzabile e' la home; le schede vivono in #voce/<id>)
    oggi = datetime.date.today().isoformat()
    sitemap_url = [SITE_URL] + [u for u in (NETLIFY_URL, GH_PAGES_URL)
                                if u != SITE_URL]
    (SITE / "robots.txt").write_text(
        "User-agent: *\nAllow: /\n\n" +
        "".join(f"Sitemap: {u}sitemap.xml\n" for u in sitemap_url),
        encoding="utf-8")
    (SITE / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        "  <url>\n"
        f"    <loc>{SITE_URL}</loc>\n"
        f"    <lastmod>{oggi}</lastmod>\n"
        "    <changefreq>weekly</changefreq>\n"
        "    <priority>1.0</priority>\n"
        "  </url>\n"
        "</urlset>\n", encoding="utf-8")

    # index.html = mockup.html + flag statico + URL del deploy corrente
    html = HTML.read_text(encoding="utf-8")
    html = html.replace("https://tartarbyte.github.io/"
                        "Dizionario-Siciliano-Italiano-Traina/", SITE_URL)
    html = html.replace("</head>", "<script>window.__STATIC__=1;</script>\n</head>")
    (SITE / "index.html").write_text(html, encoding="utf-8")

    size = sum(f.stat().st_size for f in SITE.rglob("*") if f.is_file())
    print(f"site/ pronto: {len(voci)} voci, {n_img} immagini, "
          f"{n_hit} evidenziate, {size / 1e6:.0f} MB, "
          f"{time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
