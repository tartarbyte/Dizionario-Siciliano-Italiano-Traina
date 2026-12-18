#!/usr/bin/env python3
"""Gate umano: 50 confini di voce stratificati -> fogli con strisce renderizzate.

Per ogni voce campionata si rende dalla regione della pagina la striscia
che contiene l'ultima riga della voce precedente + la testa della voce
(cio' che un umano guarda per dire "qui inizia una nuova voce").

Output:
    checks/boundary-check.pdf      5 fogli x 10 strisce (etichettate)
    checks/boundary-check.json     metadata del campione (verifiche da compilare)

Uso: python3 make_boundary_check.py [--seed 7]
"""
import argparse
import json
import random
from pathlib import Path

import pymupdf

PDF = "data/traina_nuovo_vocabolario_siciliano.pdf"
ZOOM = 2.4
STRISCE_PER_FOGLIO = 10


def campiona(voci, seed):
    random.seed(seed)
    per = {"casuale": [], "rimando": [], "breve": [], "senza_categoria": [],
           "multipagina": [], "inizio_pagina": []}
    for v in voci:
        if len(v["pagine"]) > 1:
            per["multipagina"].append(v)
        if "rimando" in v["flag"]:
            per["rimando"].append(v)
        if "voce_molto_breve" in v["flag"]:
            per["breve"].append(v)
        if "testa_senza_categoria" in v["flag"]:
            per["senza_categoria"].append(v)
    # inizio di pagina: la voce inizia all'ultima riga della pagina prima
    # (gestita direttamente: voci il cui head e' l'ultima riga utile)
    per["casuale"] = list(voci)
    scelte, visti = [], set()
    piani = [("casuale", 20), ("rimando", 10), ("breve", 8),
             ("senza_categoria", 6), ("multipagina", 6)]
    for tipo, n in piani:
        pool = [v for v in per[tipo] if id(v) not in visti]
        random.shuffle(pool)
        for v in pool[:n]:
            scelte.append({"tipo": tipo, "lemma": v["lemma"],
                           "pagina": v["pagina_inizio"],
                           "intestazione": v["intestazione"],
                           "prima_riga": v["testo_integrale"].split("\n")[0],
                           "pagine": v["pagine"]})
            visti.add(id(v))
    return scelte


def y_testa(pagine, voce):
    """y0 della riga di testa della voce (prima riga del suo testo)."""
    p = pagine.get(voce["pagina"])
    if not p:
        return None
    prima = voce["prima_riga"][:40]
    for c in p["colonne"]:
        for r in c:
            if r["testo"].startswith(prima[:25]):
                return r["y0"], r["x0"]
    # fallback: prima riga bold+indent della pagina
    for c in p["colonne"]:
        for r in c:
            if r["bold"] and round(r["x0"]) >= 60:
                return r["y0"], r["x0"]
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--seed", type=int, default=7)
    args = ap.parse_args()
    voci = [json.loads(l) for l in open("data/voci.jsonl", encoding="utf-8")]
    pagine = {p["pagina"]: p for p in
              (json.loads(l) for l in open("data/pagine.jsonl", encoding="utf-8"))}
    scelte = campiona(voci, args.seed)
    src = pymupdf.open(PDF)
    out = pymupdf.open()
    sheet = None
    y = 0.0
    risultati = []
    for i, s in enumerate(scelte):
        if i % STRISCE_PER_FOGLIO == 0:
            sheet = out.new_page(width=595, height=842)
            y = 36
        info = y_testa(pagine, s)
        if not info:
            s["verifica"] = "non_renderizzata"
            risultati.append(s)
            continue
        y0, x0 = info
        clip = pymupdf.Rect(45, max(0, y0 - 20), 380, min(560, y0 + 14))
        etichetta = f"{i + 1}. {s['lemma']} (p.{s['pagina']}) [{s['tipo']}]"
        sheet.insert_text((36, y + 9), etichetta, fontsize=7.5,
                          fontname="helv")
        # rettangolo con l'aspect della striscia (niente stiramenti)
        h = 30.0
        w = h * (clip.width / clip.height)
        r = pymupdf.Rect(36, y + 12, 36 + w, y + 12 + h)
        sheet.show_pdf_page(r, src, s["pagina"] - 1, clip=clip)
        s["indice"] = i + 1
        s["verifica"] = ""  # da compilare: OK / KO
        risultati.append(s)
        y += 48
        if y > 780 and i % STRISCE_PER_FOGLIO != STRISCE_PER_FOGLIO - 1:
            sheet = out.new_page(width=595, height=842)
            y = 36
    Path("checks").mkdir(exist_ok=True)
    out.save("checks/boundary-check.pdf")
    with open("checks/boundary-check.json", "w", encoding="utf-8") as f:
        json.dump(risultati, f, ensure_ascii=False, indent=1)
    print(f"campione: {len(risultati)} voci -> checks/boundary-check.pdf "
          f"({out.page_count} fogli)")
    out.close()
    src.close()


if __name__ == "__main__":
    main()
