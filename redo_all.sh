#!/bin/bash
# Rigenera TUTTO il dataset Traina dal PDF (strato strutturato rigenerabile
# sopra il dato grezzo; pagine.jsonl e voci.jsonl non vengono mai toccati a
# mano). Eseguire dalla radice del repo.
set -e
.venv/bin/python extract_spans.py data/traina_nuovo_vocabolario_siciliano.pdf \
    --volumes volumes.json > data/pagine.jsonl 2> logs/extract.log
.venv/bin/python parse_entries.py data/pagine.jsonl \
    > data/voci.jsonl 2> logs/parse.log
.venv/bin/python structure_entries.py data/voci.jsonl \
    > data/voci-strutturate.jsonl 2> logs/structure.log
.venv/bin/python validate_entries.py data/voci.jsonl > logs/validate.log
.venv/bin/python summarize_corpus.py > logs/summary.txt
echo "fatto: vedi logs/summary.txt"
