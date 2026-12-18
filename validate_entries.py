#!/usr/bin/env python3
"""Controlli di coerenza sulle voci Traina (layer 1).

Uso: python3 validate_entries.py data/voci.jsonl [--max-esempi 8]

Verifica:
- chiavi dello schema;
- ordine alfabetico (accenti/cifre omografe normalizzati);
- CONFINI PERSI: righe successive alla prima che matcherebbero una testa
  (match_testa) = una voce non tagliata dentro un'altra (il controllo
  piu' importante: i confini persi NON producono inversioni);
- duplicati, testo/lemma vuoti, lemmi anomali.
"""
import argparse
import json
import re
import sys
import unicodedata
from collections import Counter

from parse_entries import match_testa

CHIAVI = {"lemma", "intestazione", "pos", "pagina_inizio", "pagine",
          "folio_inizio", "foli", "seq_inizio", "testo_integrale",
          "segmenti", "flag", "confidenza_confini", "metodo"}


def chiave_ordine(lemma: str) -> str:
    s = unicodedata.normalize("NFD", lemma.lower())
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    s = re.sub(r"[¹²³⁴⁵1-9]", "", s).strip()
    return s


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("input")
    ap.add_argument("--max-esempi", type=int, default=8)
    args = ap.parse_args()
    voci = [json.loads(l) for l in open(args.input, encoding="utf-8")
            if l.strip()]
    n = len(voci)
    mancanti = sum(1 for v in voci if CHIAVI - set(v))
    inversi = []
    prec = None
    for v in voci:
        k = chiave_ordine(v["lemma"])
        if prec and k < prec[0]:
            inversi.append((prec[1], v["lemma"], v["pagina_inizio"]))
        prec = (k, v["lemma"])
    dup = [k for k, c in Counter(chiave_ordine(v["lemma"])
                                 for v in voci).items() if c > 1]
    testi_vuoti = sum(1 for v in voci if not v["testo_integrale"].strip())
    lemma_vuoti = sum(1 for v in voci if not v["lemma"].strip())
    lemma_lunghi = [v["lemma"] for v in voci if len(v["lemma"]) > 45]
    # CONFINI PERSI: righe dentro la voce che sarebbero state teste
    persi = []
    for v in voci:
        righe = v["testo_integrale"].split("\n")[1:]
        hit = []
        for r in righe:
            t = r.strip()
            m = match_testa(t)
            # rigoroso: forma di testa reale (maiuscola + minuscola, non
            # locuzione tutto maiuscolo), categoria stampata di >= 3 caratteri
            # (niente "p."/"v." presi per caso) o rimando esplicito
            if (m[0] and re.match(r"^[A-Z][a-zà-ÿ]", t)
                    and "testa_senza_categoria" not in (m[4] or [])
                    and (m[3] is None or len(m[3]) >= 3)):
                hit.append(t)
        if hit:
            persi.append((v["lemma"], v["pagina_inizio"], hit[0][:60]))
    enormi = sum(1 for v in voci if len(v["testo_integrale"]) > 60_000)
    rimandi = sum(1 for v in voci if "rimando" in v["flag"])
    senza_target = sum(1 for v in voci if "rimando" in v["flag"]
                       and " V. " not in v["intestazione"]
                       and not v["intestazione"].rstrip().endswith("V.")
                       and ". V." not in v["intestazione"])

    print(f"voci={n} chiavi_mancanti={mancanti}")
    print(f"ordine alfabetico: inversioni={len(inversi)}")
    for x in inversi[:args.max_esempi]:
        print("   inversione:", x)
    print(f"confini persi (testa dentro la voce): {len(persi)} "
          f"({len(persi) / max(n, 1):.2%})")
    for x in persi[:args.max_esempi]:
        print("   perso:", x)
    print(f"lemmi duplicati (stessa chiave): {len(dup)} -> {dup[:8]}")
    print(f"testo_vuoto={testi_vuoti} lemma_vuoto={lemma_vuoti} "
          f"voce_enorme={enormi} lemma_lunghi(>45)={len(lemma_lunghi)}")
    for x in lemma_lunghi[:5]:
        print("   lemma lungo:", x)
    print(f"rimandi={rimandi} senza_target_visibile={senza_target}")
    print(f"sensi/struttura: vedere structure_entries.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
