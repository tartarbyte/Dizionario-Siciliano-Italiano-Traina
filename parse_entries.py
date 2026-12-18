#!/usr/bin/env python3
"""Parser Traina v1: pagine JSONL (da extract_spans.py) -> voci JSONL.

Macchina a stati deterministica, nessun LLM. Tarature sul corpus completo
(vedi PROVENANCE.md):

- SEGNALE DI TESTA: rientro (x0 65.3 vs margine 51.1) OPPURE neretto.
  Il neretto e' affidabile qui (PDF nato digitale, non OCR): 98,4% delle
  teste e' bold; le righe bold non-teste sono i titoli di sezione.
- POS misurati (600 pagine): s. m., s. f., s. m. e f., add., avv.,
  v. a./intr./n./refl., pron., num., prep., cong., part., loc., n., art.,
  agg., dim., sup., verb., accr., pegg., fem., modif., vilif., p., pl.,
  vezz., posto avv., modo avv., f. di ... ; piu' il rimando "V. X".
- FORME DI TESTA misurate:
  B) "Lemma POS" senza punto dopo il lemma ("Abbreviari v. a. ...");
  A) "Lemma. <resto>": resto = POS (anche dopo parentetici:
     "Abbaguttutamenti. (SCOB.) avv.") oppure inizia maiuscola =
     definizione senza categoria ("Addottu. Pesce. V. DOTTU.").
  Il lemma si ferma al PRIMO punto seguito da spazio.
- RIGHE ESCLUSE: pagine 1-27 (frontespizio/indice), 4653-4654
  (Avvertenza del Supplemento), titoli di sezione (x0 >= 150), "FINE".
- Sillabazione: trattino hard a fine riga, unito solo fra minuscole.
  Il grezzo resta in testo_integrale.

Ogni voce emette SEMPRE: testo_integrale, provenienza (pagina/seq/folio),
flag, confidenza. Niente campi inventati.

Uso:
    python3 parse_entries.py data/pagine.jsonl > data/voci.jsonl
    python3 parse_entries.py data/pagine.jsonl --solo-flag > coda.jsonl
"""
import argparse
import json
import re
import sys
import unicodedata
from collections import Counter

BODY_START = 28            # prime voci a p. 28
SKIP_PAGES = {4653, 4654}  # Avvertenza del Supplemento (testo, non voci)
MARGINE = 51.0             # x0 del testo non rientrato (misurato: 51.1)
INDENT_MIN = 8.0           # rientro minimo per una testa (teste a 65.3)
TITLE_X0 = 150.0           # sopra: titoli centrati (lettera, "Supplemento")
FINE_RE = re.compile(r"^FINE\.?$")

# POS del Traina (inventario misurato su 600 pagine)
POS = (r"(?:s\.\s*[mf]\.(?:\s*e\s*[mf]\.)?|s\.[mf]\.|add\.|avv\.|"
       r"v\.\s*(?:[Rr]ifl\.\s*)?(?:[a-z]{1,6}\.)?(?:\s+[a-z]{1,6}\.)?|"
       r"intr\.(?:\s*pass\.)?|tr\.|"
       r"pron\.|num\.|prep\.|cong\.|conj\.|interj\.|inter\.|part\.|loc\.|"
       r"n\.|art\.|agg\.|dim\.|sup\.|verb\.|accr\.|pegg\.|fem\.|modif\.|"
       r"vilif\.|p\.|pl\.|vezz\.|posto\s+avv\.|modo\s+avv\.|mod\.\s*avv\.|"
       r"f\.\s*di|dim(?:in)?\.|int\.|T\.\s*[a-z]+\.)")
# parole di lemma: NESSUN punto dentro (il lemma finisce al primo punto,
# altrimenti il lazy inghiotte il resto della testa: "Abbaciurru. V.");
# fra parole: spazio o virgola ("Abbeccè, Abbezzè, Abbizzì.")
WORD = r"[A-Za-zÀ-ÿ’–—][\wÀ-ÿ'’\-]*"
VSEP = r"(?:\s*,\s*|\s+)"
LEMMA_HEAD = (r"[A-ZÀ-Ù’][\wÀ-ÿ'’\-]*(?:" + VSEP + WORD + r"){0,7}?")
LEMMA_BASSO = (r"[a-zà-ÿ][\wÀ-ÿ'’\-]*(?:" + VSEP + WORD + r"){0,7}?")
# parentetico spezzato/approssimato fra lemma e categoria: "(VINCI) v. a."
PAR = r"(?:\s*\([^)]{0,80}?\))*"
# fra lemma e categoria: ALMENO un separatore (senza, la coda del lemma
# finirebbe dentro il POS: "Sup." -> lemma "Su" + pos "p.")
SEP = r"(?:\s*[,.;:!?]+\s*|\s+)"
FORM_B = re.compile(r"^(?P<lemma>" + LEMMA_HEAD + r")" + PAR + SEP +
                    r"(?P<pos>" + POS + r"|V\.(?=\s+[A-ZÀ-Ù’]))"
                    r"(?=[\s.,;:(]|$)")
FORM_B_BASSO = re.compile(r"^(?P<lemma>" + LEMMA_BASSO + r")" + PAR + SEP +
                          r"(?P<pos>" + POS + r")(?=[\s.,;:(]|$)")
# separatore fra lemma e definizione: punteggiatura (anche senza spazio:
# "Arrimazzàta.9 s. f.") oppure spazio ("Bomprudi o Bomprudi ti fazza…")
SEP_A = r"(?:\s*[.,:!?]\s*|\s+)"
# parole finali in "!"/"?" appartenenti alla testa: "Ah, Ahi! Esclamazione…"
EXTRA = r"(?:\s*[,.]\s+[A-Za-zÀ-ÿ][\wÀ-ÿ'’\-]*[!?]|\s+[A-Za-zÀ-ÿ][\wÀ-ÿ'’\-]*[!?])*"
FORM_A = re.compile(r"^(?P<lemma>" + LEMMA_HEAD + EXTRA + r")" + PAR +
                    SEP_A + r"(?P<rest>.+)$")
RIMANDO_HEAD = re.compile(
    r"^V\.\s+[A-ZÀ-Ù’][A-ZÀ-Ù0-9'’\-]*(?:\s+[A-ZÀ-Ù0-9'’\-]+)*"
    r"(?:\.(?=\s|$|\|))?")
POS_START = re.compile(r"^(?:" + POS + r"|V\.(?=\s+[A-ZÀ-Ù’]))")
# POS iniziale di riga quando la categoria e' spezzata su due righe
# ("…Ndoramentu. s." + "m. Doramento" / "…Abbundantimenti." + "avv. sup.")
SPLIT_POS = re.compile(r"^(?:" + POS + r"|V\.(?=\s+[A-ZÀ-Ù’])"
                       r"|[a-z]{2,8}\.(?=\s))")
# riga che e' solo un lemma (per il taglio a cavallo di riga)
SHAPE_LEMMA = re.compile(r"^[A-ZÀ-Ù’][\wÀ-ÿ'’.,\- ]*[.,]?$")
# "e derivati. V. X" / "derivati: V. X" dopo il lemma
DERIV = re.compile(r"^(?:e\s+)?deriv(?:ati)?\s*[:.]?\s*", re.I)
# nota dell'editor dell'e-book ("2 Nel testo: …", "9 nota per l'edizione…")
NOTA_RE = re.compile(r"^\d{1,2}\s+(?:Nel testo|nota per)")

FLAG_STRUTTURALI = {"rimando", "testa_senza_categoria",
                    "testa_a_cavallo_riga", "testa_minuscola",
                    "nota_editoriale", "voce_molto_breve"}


def normalizza_lemma(s: str) -> str:
    s = unicodedata.normalize("NFC", s.strip().rstrip(".,;:!?").lower())
    return re.sub(r"\s+", " ", s)


def _rimando(testo: str, lemma: str, dopo_v: int):
    """Intestazione di rimando = fino al bersaglio 'V. TARGET.'."""
    fine = dopo_v
    mt = re.match(r"\s+[A-ZÀ-Ù0-9'’]{2,}(?:\s+[A-ZÀ-Ù0-9'’\-]+)*"
                  r"(?:\.(?=\s|$|\|))?", testo[fine:])
    if mt:
        fine += mt.end()
    if testo[fine:fine + 1] == ".":
        fine += 1
    return "rimando", lemma, testo[:fine].strip(), None, ["rimando"]


def match_testa(testo: str):
    """(tipo, lemma, intestazione, pos, flag) oppure (None, None, None, None, [])."""
    m = FORM_B.match(testo)          # "Lemma [parentetici] POS/V." per primo
    if m:
        lemma = normalizza_lemma(m.group("lemma"))
        if len(lemma) >= 1:
            pos = m.group("pos").strip()
            if pos.startswith("V."):   # solo la maiuscola: "v. intr." non e' un rimando
                return _rimando(testo, lemma, m.end())
            return "voce", lemma, testo[:m.end()].strip(), pos, []
    m = FORM_A.match(testo)          # "Lemma. <resto>"
    if m:
        lemma = normalizza_lemma(m.group("lemma"))
        if len(lemma) < 1:
            return None, None, None, None, []
        rest = m.group("rest")
        # testa = "Lemma." (fino al segno che chiude il lemma)
        i = m.start("rest")
        while i > 0 and testo[i - 1] in " \t":
            i -= 1
        testa = testo[:i]
        # parentetici prima della categoria: "(SCOB.) avv." / "(SPAT.) V. X."
        rest_nopar = re.sub(r"^(?:\([^)]{0,80}\)\s*)+", "", rest)
        par_len = len(rest) - len(rest_nopar)
        # parentetico spezzato/aperto dalla composizione: "(A l'. V. X"
        if rest_nopar.startswith("("):
            mfr = re.match(r"^\([^)]{1,15}?\.\s*", rest_nopar)
            if mfr:
                par_len += mfr.end()
                rest_nopar = rest_nopar[mfr.end():]
        # cifra di nota editoriale appiccicata ("Arrimazzàta.9 s. f.")
        mdig = re.match(r"^\d{1,2}\s+", rest_nopar)
        if mdig:
            par_len += mdig.end()
            rest_nopar = rest_nopar[mdig.end():]
        # "e derivati. V. X" / "derivati: V. X" -> comunque un rimando
        mder = DERIV.match(rest_nopar)
        if mder:
            par_len += mder.end()
            rest_nopar = rest_nopar[mder.end():]
        mp = POS_START.match(rest_nopar)
        if mp:
            fine = m.start("rest") + par_len + mp.end()
            if mp.group(0).startswith("V."):  # solo "V." maiuscolo = vedi
                mr = RIMANDO_HEAD.match(rest_nopar)
                if mr:
                    fine = m.start("rest") + par_len + mr.end()
                if testo[fine:fine + 1] == ".":
                    fine += 1
                return ("rimando", lemma, testo[:fine].strip(), None,
                        ["rimando"])
            return "voce", lemma, testo[:fine].strip(), mp.group(0).strip(), []
        mr = RIMANDO_HEAD.match(rest_nopar)
        if mr:
            fine = m.start("rest") + par_len + mr.end()
            if testo[fine:fine + 1] == ".":
                fine += 1
            return "rimando", lemma, testo[:fine].strip(), None, ["rimando"]
        # definizione senza categoria stampata (la riga e' in grassetto +
        # rientrata, quindi e' una testa)
        return ("voce", lemma, testa.strip(), None, ["testa_senza_categoria"])
    return None, None, None, None, []


def de_sillaba(testo: str) -> str:
    """Ricuce la sillabazione a fine riga: soft hyphen (assente) e
    trattino hard fra minuscole ('scema-\\nre' -> 'scemare')."""
    testo = re.sub(r"([\wÀ-ÖØ-öø-ÿ])\u00ad\n([\wÀ-ÖØ-öø-ÿ])", r"\1\2", testo)
    return re.sub(r"([a-zà-öø-ÿ])-\n([a-zà-öø-ÿ])", r"\1\2", testo)


def analizza(riga, prev=None):
    """(è testa, tipo, lemma, intestazione, pos, flag) per una riga."""
    testo = riga["testo"]
    if riga["x0"] >= TITLE_X0:
        return False, None, None, None, None, ["titolo_sezione"]
    if FINE_RE.match(testo):
        return False, None, None, None, None, ["fine"]
    if not (riga["bold"] or riga["indent"] >= INDENT_MIN):
        return False, None, None, None, None, []
    # nota dell'editor dell'e-book: non e' contenuto del dizionario
    if NOTA_RE.match(testo):
        return False, None, None, None, None, ["nota_editoriale"]
    if testo[:1].islower():
        # testa minuscola stampata ("accapunatu. add."): solo con categoria
        # esplicita, e mai dopo una riga troncata da trattino (quella e'
        # la continuazione della testa precedente)
        if prev is not None and prev["testo"].rstrip().endswith("-"):
            return False, None, None, None, None, []
        m = FORM_B_BASSO.match(testo)
        if m and len(normalizza_lemma(m.group("lemma"))) >= 3:
            return (True, "voce", normalizza_lemma(m.group("lemma")),
                    testo[:m.end()].strip(), m.group("pos").strip(),
                    ["testa_minuscola"])
        return False, None, None, None, None, []
    tipo, lemma, intestazione, pos, flag = match_testa(testo)
    if tipo:
        return True, tipo, lemma, intestazione, pos, flag
    # riga in grassetto a inizio paragrafo che non e' una testa nota:
    # puo' essere una testa spezzata -> recupero nel parse
    if riga["bold"] and re.match(r"^[A-ZÀ-Ù’]", testo):
        return False, None, None, None, None, ["bold_inizio_riga_non_classificato"]
    return False, None, None, None, None, []


def stream(pagine):
    """Righe di corpo in ordine di lettura, con flag di pagina."""
    out = []
    for p in sorted(pagine, key=lambda x: x["seq"] or 0):
        if p["pagina"] < BODY_START or p["pagina"] in SKIP_PAGES:
            continue
        for col in p["colonne"]:
            for i, r in enumerate(col):
                out.append({
                    "testo": r["testo"], "bold": r["bold"], "x0": r["x0"],
                    "y0": r["y0"], "size": r["size"], "span": r.get("span") or [],
                    "pagina": p["pagina"], "seq": p["seq"],
                    "folio": p.get("folio"),
                    "indent": round(r["x0"] - MARGINE, 1),
                    "ultima_di_pagina": i == len(col) - 1,
                })
    return out


def parse(righe):
    voce = None
    orfane = 0
    for idx, riga in enumerate(righe):
        prev = righe[idx - 1] if idx else None
        nxt = righe[idx + 1] if idx + 1 < len(righe) else None
        # 1) testa troncata dal trattino di fine riga: prova PRIMA l'unione
        #    con la riga successiva ("…Accravac-" + "cari. v. a. …")
        unita = None
        if (riga["testo"].endswith("-") and nxt is not None
                and nxt["pagina"] == riga["pagina"]
                and not nxt["bold"] and nxt["indent"] < INDENT_MIN
                and (riga["bold"] or riga["indent"] >= INDENT_MIN)):
            t2, l2, i2, p2, f2 = match_testa(
                riga["testo"].rstrip()[:-1] + nxt["testo"].lstrip())
            if t2:
                unita = (True, t2, l2, i2, p2, f2)
        if unita:
            inizio, tipo, lemma, intestazione, pos, flag = unita
        else:
            inizio, tipo, lemma, intestazione, pos, flag = analizza(riga, prev)
        # recupero testa non classificata (riga bold + rientro + maiuscola)
        if (not inizio and "bold_inizio_riga_non_classificato" in flag):
            ok = False
            # 2) categoria spezzata sulla riga successiva:
            #    "…Abbundantimenti." + "avv. sup. …"
            if (not ok and nxt is not None
                    and (nxt["pagina"] == riga["pagina"]
                         or riga["ultima_di_pagina"])
                    and not nxt["bold"] and nxt["indent"] < INDENT_MIN
                    and SPLIT_POS.match(nxt["testo"])
                    and len(riga["testo"]) <= 90
                    and SHAPE_LEMMA.match(riga["testo"])
                    and ":" not in riga["testo"]
                    and "|" not in riga["testo"]):
                lemma_txt = re.sub(r"\.\s+\S+$", "", riga["testo"])
                inizio, tipo = True, "voce"
                lemma = normalizza_lemma(lemma_txt.rstrip("., "))
                intestazione = riga["testo"].strip()
                pos = None
                flag = ["testa_a_cavallo_riga", "testa_senza_categoria"]
                ok = True
            # 3) taglio di sicurezza: grassetto + rientro + maiuscola = testa
            #    (forma non codificata: in coda di revisione)
            if not ok:
                mhead = re.match(r"^.*?[.,:!?]", riga["testo"])
                intestazione = (mhead.group(0) if mhead
                                else riga["testo"].strip())
                inizio, tipo = True, "voce"
                lemma = normalizza_lemma(
                    re.split(r"[.,:!?]", riga["testo"])[0])
                pos = None
                flag = ["testa_non_riconosciuta"]
        if inizio:
            if voce:
                yield chiudi(voce)
            voce = {"lemma": lemma, "intestazione": intestazione, "pos": pos,
                    "flag": list(flag), "righe": [riga],
                    "pagina_inizio": riga["pagina"],
                    "seq_inizio": riga["seq"], "folio_inizio": riga["folio"]}
        elif voce is not None:
            voce["righe"].append(riga)
            for f in flag:
                if f not in voce["flag"]:
                    voce["flag"].append(f)
        else:
            orfane += 1
    if voce:
        yield chiudi(voce)
    return orfane


def chiudi(voce: dict) -> dict:
    righe = voce.pop("righe")
    testo = de_sillaba("\n".join(r["testo"] for r in righe))
    pagine = sorted({r["pagina"] for r in righe})
    foli = sorted({r["folio"] for r in righe if r["folio"]})
    flag = voce["flag"]
    if len(testo) < 40 and "rimando" not in flag:
        flag.append("voce_molto_breve")
    if len(testo) > 60_000:
        flag.append("voce_enorme_verificare_confini")
    return {
        "lemma": voce["lemma"],
        "intestazione": voce["intestazione"],
        "pos": voce["pos"],
        "pagina_inizio": voce["pagina_inizio"],
        "pagine": pagine,
        "folio_inizio": voce["folio_inizio"],
        "foli": foli,
        "seq_inizio": voce["seq_inizio"],
        "testo_integrale": testo,
        "segmenti": [{"testo": s["testo"], "font": s["font"]}
                     for r in righe for s in r["span"]],
        "flag": flag,
        "confidenza_confini": (0.6 if any(f not in FLAG_STRUTTURALI
                                          for f in flag) else 0.95),
        "metodo": "regole-v1",
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("input", help="pagine.jsonl da extract_spans.py")
    ap.add_argument("--solo-flag", action="store_true",
                    help="emetti solo le voci con flag")
    args = ap.parse_args()
    with open(args.input, encoding="utf-8") as f:
        pagine = [json.loads(line) for line in f if line.strip()]
    righe = stream(pagine)
    n = n_flag = 0
    contatore = Counter()
    for voce in parse(righe):
        n += 1
        if voce["flag"]:
            n_flag += 1
            for f in voce["flag"]:
                contatore[f.split(":")[0]] += 1
        if args.solo_flag and not voce["flag"]:
            continue
        print(json.dumps(voce, ensure_ascii=False))
    print(f"voci={n} con_flag={n_flag} ({n_flag / max(n, 1):.1%})",
          file=sys.stderr)
    for f, c in contatore.most_common():
        print(f"  flag {f}: {c}", file=sys.stderr)


if __name__ == "__main__":
    main()
