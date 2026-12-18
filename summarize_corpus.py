#!/usr/bin/env python3
"""Sintesi del corpus Traina da data/*.jsonl -> metriche su stdout."""
import json
from collections import Counter


def main():
    voci = [json.loads(l) for l in open("data/voci.jsonl", encoding="utf-8")]
    strut = [json.loads(l) for l in
             open("data/voci-strutturate.jsonl", encoding="utf-8")]
    npag = sum(1 for _ in open("data/pagine.jsonl", encoding="utf-8"))
    flags = Counter()
    pos = Counter()
    for v in voci:
        for f in v["flag"]:
            flags[f.split(":")[0]] += 1
        pos[v["pos"] or "(nessuna)"] += 1
    nsensi = sum(len(v["sensi"]) for v in strut)
    parent = Counter(p["tipo"] for v in strut for s in v["sensi"]
                     for p in s["parentetici"])
    etim = sum(1 for v in strut if v["etimologia"])
    ncit = sum(len(s["citazioni"]) for v in strut for s in v["sensi"])
    voci_cit = sum(1 for v in strut if any(s["citazioni"] for s in v["sensi"]))
    nrim = sum(1 for v in strut if "rimando" in v["flag"])
    rim_targets = sum(len(v["rimandi"]) for v in strut)
    coda = sum(1 for v in strut if v["coda_llm"])
    pagine = sorted({p for v in voci for p in v["pagine"]})
    print(f"pagine corpus      : {npag} (pagine con voci: {len(pagine)})")
    print(f"voci               : {len(voci)}")
    print(f"  con flag         : {sum(1 for v in voci if v['flag'])} "
          f"({sum(1 for v in voci if v['flag']) / len(voci):.1%})")
    print(f"  rimandi          : {nrim} ({nrim / len(voci):.1%}) "
          f"con {rim_targets} bersagli")
    print(f"sensi (||)         : {nsensi} "
          f"({nsensi / len(voci):.2f} per voce)")
    print(f"parentetici        : {sum(parent.values())} -> {dict(parent)}")
    print(f"voci con etimologia: {etim} ({etim / len(voci):.1%})")
    print(f"citazioni (fonti)  : {ncit} in {voci_cit} voci "
          f"({voci_cit / len(voci):.1%})")
    print(f"coda revisione     : {coda} ({coda / len(voci):.2%})")
    print("\nflag:")
    for f, c in flags.most_common():
        print(f"  {f}: {c} ({c / len(voci):.1%})")
    print("\ncategorie stampate (top 25):")
    for p, c in pos.most_common(25):
        print(f"  {p}: {c}")


if __name__ == "__main__":
    main()
