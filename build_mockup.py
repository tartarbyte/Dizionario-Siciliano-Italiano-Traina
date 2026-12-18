#!/usr/bin/env python3
"""Costruisce il DB SQLite del mock-up Traina da data/voci-strutturate.jsonl.

- tabella `voci`: record snello per la scheda (con testo integrale per la
  vista "testo"), piu' colonne per l'indice;
- indice FTS5 `ricerca` su lemma + definizioni + parentetici + rimandi.

Uso: python3 build_mockup.py
"""
import json
import os
import re
import sqlite3
import unicodedata


def norm(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


def main():
    src = "data/voci-strutturate.jsonl"
    db_path = "data/mockup.sqlite"
    if os.path.exists(db_path):
        os.remove(db_path)
    db = sqlite3.connect(db_path)
    db.execute("""CREATE TABLE voci(
        id INTEGER PRIMARY KEY, lemma TEXT, lemma_norm TEXT,
        pagine TEXT, pagina_inizio INT, n_sensi INT, n_rim INT, json TEXT)""")
    db.execute("""CREATE VIRTUAL TABLE ricerca USING fts5(
        lemma, testo, content='', tokenize='unicode61 remove_diacritics 2')""")
    n = 0
    with open(src, encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            v = json.loads(line)
            n += 1
            parti = [v.get("etimologia") or ""]
            ncit = 0
            for s in v["sensi"]:
                parti.append(s.get("definizione") or "")
                for p in s.get("parentetici") or []:
                    parti.append(p.get("testo") or "")
                ncit += len(s.get("citazioni") or [])
            parti.extend(v.get("rimandi") or [])
            record = {k: v.get(k) for k in (
                "lemma", "pagina_inizio", "pagine", "folio_inizio", "foli",
                "seq_inizio", "intestazione", "pos", "etimologia", "sensi",
                "rimandi", "residuo", "flag", "confidenza_confini",
                "confidenza", "coda_llm", "metodo", "testo_integrale")}
            db.execute(
                "INSERT INTO voci(id,lemma,lemma_norm,pagine,pagina_inizio,"
                "n_sensi,n_rim,json) VALUES(?,?,?,?,?,?,?,?)",
                (n, record["lemma"], norm(record["lemma"]),
                 ",".join(map(str, record["pagine"])),
                 record["pagina_inizio"], len(record["sensi"]),
                 len(record["rimandi"]),
                 json.dumps(record, ensure_ascii=False)))
            db.execute("INSERT INTO ricerca(rowid, lemma, testo) VALUES(?,?,?)",
                       (n, record["lemma"], "\n".join(parti)))
    db.commit()
    db.execute("INSERT INTO ricerca(ricerca) VALUES('optimize')")
    db.commit()
    db.close()
    print(f"{n} voci -> {db_path} ({os.path.getsize(db_path) / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
