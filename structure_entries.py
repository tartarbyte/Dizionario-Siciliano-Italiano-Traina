#!/usr/bin/env python3
"""Strutturazione interna voce Traina: testo_integrale -> sensi/parentetici.

Regole deterministiche, tarate sulle convenzioni reali del vocabolario
(vedi PROVENANCE.md). Niente inventato: si struttura solo cio' che e'
stampato.

- Intestazione: calcolata dal parser (lemma + categoria + bersaglio del
  rimando). Qui si toglie dal testo per avere il corpo.
- Sensi: il Traina NON numera i sensi: li separa con "||" in linea
  ("…calma. || La figura del numero…"). Ogni segmento = un senso,
  `n` = ordine di stampa (DERIVATO, non stampato).
- Parentetici: classificati in modo deterministico in
  etimologia (lingua: "(Gr. …)"), fonte (sigla maiuscola: "(MELI)",
  "(SCOB.)"), luogo ("(In Licata)") o altro (glosse: "(così a Firenze)").
  Il testo grezzo del parentetico resta sempre in `testo`.
- Citazioni: i parentetici di tipo fonte diventano citazioni della voce
  ({fonte, testo}); il resto resta nei parentetici del senso.
- Rimandi: "V. TARGET" (maiuscolo) e "Lo stesso che TARGET" nel testo.

Uso:
    python3 structure_entries.py data/voci.jsonl > data/voci-strutturate.jsonl
"""
import argparse
import json
import re
import sys

# lingue ammesse nell'etimologia (abbreviazioni stampate)
LINGUE = (r"Gr|Lat|It|Ar|Arab|Sp|Fr|Ge|Per|Pers|Ebr|Celt|Sass|Lomb|Prov|Cat|"
          r"Port|Ingl|Rom|Grec|Oll|Fin|Turc|Cimb|Etiop|Egiz|Sanscr|Cin|Giap|"
          r"Eusk|Basc|Bret|Fiam|Danes|Norv|Sved|Pol|Russ|Cec|Croaz|Serb|Bulg|"
          r"Spagn|Tedes|Ingr|Ebraic|Greco|Lat|Tosc|Napol|Milan|Venet|Berg|"
          r"Salent|Piem|Lombard|Calabr|Sard|Cors|Gall|Iber|Angl|Scand|Finn|"
          r"Sam|Calde|Assir|Egiz|Ind|Cin|Giap|Tartar|Moscov|Turc|Armen|Georg")
ETIM_RE = re.compile(r"^(?:" + LINGUE + r")\.")
LUOGO_RE = re.compile(r"^In\s+[A-ZÀ-Ù]")
# sigla/fonte: tutti i token maiuscoli (abbrev con punti, nomi propri),
# con connettori minuscoli ammessi ("D. B. e PASQ.")
FONTE_RE = re.compile(
    r"^[A-ZÀ-Ù][A-Za-zÀ-ÿ'’.\-]*(?:\s+(?:e|ed|o)?\s*"
    r"[A-ZÀ-Ù0-9][\wÀ-ÿ'’.\-]*)*$")
FONTE_USO_RE = re.compile(r"\busa\s+il\b|\busano\s+il\b", re.I)
# stoplist: non sono fonti
STOP_FONTE = {"in", "da", "per", "così", "quasi", "forse", "benchè", "lo",
              "la", "il", "un", "una", "che", "nella", "nel", "sul", "con",
              "senza", "anche", "questo", "questa", "dicesi", "detto",
              "onde", "ora", "più", "poco", "molto", "assai", "già",
              "quivi", "ivi", "quivi", "altro", "altri", "stesso", "pl",
              "fig", "ecc", "mod", "prop", "dim", "accr", "pegg", "sup"}
PARENT_RE = re.compile(r"\(([^()]{1,120})\)")
RIMANDO_V_RE = re.compile(
    r"\bV\.\s+([A-ZÀ-Ù0-9’][A-ZÀ-Ù0-9'’\- ]{1,40})")
RIMANDO_LOSSO_RE = re.compile(
    r"(?:Lo stesso che|Lo stesso di|Vedi|Cfr\.)\s+([A-ZÀ-Ù0-9’][\wÀ-ÿ'’\- ]{2,40})")


def classifica_parentetico(contenuto: str) -> str:
    c = contenuto.strip()
    if ETIM_RE.match(c):
        return "etimologia"
    if LUOGO_RE.match(c):
        return "luogo"
    if FONTE_USO_RE.search(c):
        return "fonte"
    if c[:1].isupper() and FONTE_RE.match(c):
        primo = c.split()[0].strip(".,;:").lower()
        if primo not in STOP_FONTE and len(c) <= 60:
            return "fonte"
    return "altro"


def struttura(voce: dict) -> dict:
    testo = voce["testo_integrale"]
    intestazione = (voce.get("intestazione") or "").strip()
    flag = list(voce.get("flag", []))
    # corpo: togli l'intestazione se e' un prefisso del testo
    if intestazione and testo.startswith(intestazione):
        corpo = testo[len(intestazione):].lstrip(" .:")
    else:
        corpo = testo
    # sensi: segmenti separati da "||" (n = ordine DERIVATO, non stampato)
    segmenti = [s.strip() for s in re.split(r"\s*\|\|\s*", corpo) if s.strip()]
    sensi = []
    etimologia = None
    citazioni = []
    for i, seg in enumerate(segmenti, start=1):
        parentetici = []
        for m in PARENT_RE.finditer(seg):
            contenuto = m.group(1).strip()
            tipo = classifica_parentetico(contenuto)
            parentetici.append({"testo": contenuto, "tipo": tipo})
            if tipo == "etimologia" and etimologia is None:
                etimologia = contenuto
            if tipo == "fonte":
                citazioni.append({"fonte": contenuto, "testo": seg})
        sensi.append({"n": i, "definizione": seg, "parentetici": parentetici,
                      "citazioni": [c for c in citazioni
                                    if c["testo"] == seg],
                      "testo_senso": seg})
    # rimandi nel testo
    rimandi = []
    for rx in (RIMANDO_V_RE, RIMANDO_LOSSO_RE):
        for m in rx.finditer(testo):
            t = re.sub(r"\s+", " ", m.group(1)).strip(" .,;:")
            if t and t not in rimandi and len(rimandi) < 30:
                rimandi.append(t)
    if not sensi and "rimando" in flag:
        sensi = []
    elif not sensi:
        flag.append("nessun_senso")
    confidenza = voce.get("confidenza_confini", 0.9)
    if not sensi and "rimando" not in flag:
        confidenza -= 0.2
    if len(corpo) > 60_000:
        confidenza -= 0.2
        flag.append("corpo_enorme")
    out = {**voce, "etimologia": etimologia, "sensi": sensi,
           "rimandi": rimandi, "residuo": "", "flag": flag,
           "confidenza": round(max(confidenza, 0.1), 2),
           "metodo": voce.get("metodo", "regole-v1") + "+struttura-v1"}
    out.pop("segmenti", None)  # gli span grezzi restano in pagine.jsonl
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("input", help="voci.jsonl da parse_entries.py")
    ap.add_argument("--soglia-llm", type=float, default=0.8,
                    help="sotto questa confidenza la voce va in coda")
    args = ap.parse_args()
    n = n_llm = 0
    for line in open(args.input, encoding="utf-8"):
        if not line.strip():
            continue
        voce = struttura(json.loads(line))
        voce["coda_llm"] = voce["confidenza"] < args.soglia_llm
        n += 1
        n_llm += voce["coda_llm"]
        print(json.dumps(voce, ensure_ascii=False))
    print(f"voci={n} in_coda_llm={n_llm} ({n_llm / max(n, 1):.1%})",
          file=sys.stderr)


if __name__ == "__main__":
    main()
