# Traina strutturato — progetto privato

Estrazione deterministica del **Nuovo vocabolario siciliano-italiano** di
Antonino Traina (e-book LiberLiber, PDF con text locale) in un corpus
JSONL strutturato. Replica sul Traina del metodo del progetto GDLI
(`~/gdli-progetto`): geometria → regole tipografiche → confidenza →
gate umano → LLM solo dove le regole non bastano (qui: nessun LLM).

**Stato: MVP pronto (18/12/2026).** 4.797 pagine, 56.225 voci estratte,
gate 50/50 sui confini.

**Tutto pubblico e open**: codice, pipeline e dataset sono su GitHub e
il mock-up e' online (link qui sotto). Testo del vocabolario in pubblico
dominio; estrazione e dati in CC BY 4.0; codice MIT — basta citare
(vedi `LICENSE` e `CORPUS-LICENSE.md`).

> **Sito**: <https://traina-vocabolario.netlify.app> ·
> **Repo**: <https://github.com/tartarbyte/Dizionario-Siciliano-Italiano-Traina>

---

## 1. Numeri del corpus (al 18/12/2026)

| | |
|---|---|
| pagine | 4.797 (corpo da p. 28; Avvertenza Supp. esclusa p. 4653-54) |
| **voci** | **56.225** |
| rimandi (`V. X`) | 12.680 (22,6%) con 14.990 bersagli |
| sensi (segmenti `||`) | 89.088 (1,58 per voce) |
| parentetici | 6.942 → etimologie 438 · fonti 3.529 · luoghi 294 · altro 2.681 |
| voci con citazione (fonte) | 3.357 (6,0%) |
| categorie stampate | su 40.970 voci (72,9%); senza categoria 2.575 + rimandi |
| **coda di revisione** | **44 (0,08%)** |
| confini verificati | gate 50/50 (`checks/boundary-check-results.json`) |

Dettaglio: `logs/summary.txt` (generato da `summarize_corpus.py`).

## 2. Pipeline

```
extract_spans.py       -> data/pagine.jsonl    (righe con bbox, bold, folio)
parse_entries.py       -> data/voci.jsonl      (confini: lemma, intestazione,
                                        pos, testo_integrale, flag)
structure_entries.py   -> data/voci-strutturate.jsonl (sensi ||, parentetici
                                        classificati, rimandi, confidenza)
validate_entries.py    -> logs/validate.log    (ordine, confini persi, duplicati)
summarize_corpus.py    -> logs/summary.txt
make_boundary_check.py -> checks/boundary-check.pdf|.json (gate umano)
redo_all.sh            -> rigenera tutto
```

### Comandi

```bash
uv venv --python /usr/bin/python3 .venv
uv pip install --python .venv/bin/python pymupdf

.venv/bin/python extract_spans.py data/traina_nuovo_vocabolario_siciliano.pdf \
    --volumes volumes.json > data/pagine.jsonl
.venv/bin/python parse_entries.py data/pagine.jsonl > data/voci.jsonl
.venv/bin/python structure_entries.py data/voci.jsonl > data/voci-strutturate.jsonl
.venv/bin/python validate_entries.py data/voci.jsonl
.venv/bin/python summarize_corpus.py > logs/summary.txt
./redo_all.sh          # rigenerazione totale
```

## 3. Schema dei record (JSONL)

### `data/voci.jsonl` — confini (layer 1)

`lemma` (normalizzato) · `intestazione` (testa come stampata) · `pos`
(categoria stampata o null) · `pagina_inizio`, `pagine`, `folio_inizio`,
`foli`, `seq_inizio` · `testo_integrale` (**sempre tutto il testo**,
sillabazione ricucita) · `flag` · `confidenza_confini` (0.95 / 0.6) ·
`metodo`.

**Flag**: `rimando`, `testa_senza_categoria`, `testa_a_cavallo_riga`,
`testa_minuscola`, `nota_editoriale`, `voce_molto_breve` (strutturali,
non abbassano la confidenza); `testa_non_riconosciuta`,
`voce_enorme_verificare_confini` (qualita', vanno in coda).

### `data/voci-strutturate.jsonl` — layer 2

Tutto il layer 1, piu':

- `etimologia`: primo parentetico di tipo etimologia (o null);
- `sensi[]`: segmenti separati da `||` — `{n, definizione, parentetici[],
  citazioni[], testo_senso}`; **`n` = ordine di stampa (derivato: il
  Traina non numera i sensi)**;
- `parentetici[]`: `{testo, tipo}` con tipo `etimologia|fonte|luogo|altro`
  (classificazione derivata, `testo` e' quello stampato);
- `citazioni[]`: `{fonte, testo}` (i parentetici di tipo fonte);
- `rimandi[]`: bersagli `V. X` / `Lo stesso che X` trovati nel testo;
- `residuo` (sempre vuoto: la segmentazione `||` copre tutto),
  `confidenza`, `coda_llm`.

## 4. Come funziona il taglio delle voci

Tarature in `PROVENANCE.md`. In breve: testa = riga **bold o rientrata
≥8 pt** che matcha una forma di testa (`Lemma. POS`, `Lemma POS`,
varianti con virgola/parentetici/esclamazioni, `V. X`, …). Recupero a
tre stadi per le teste spezzate (unione per trattino di riga, categoria
a cavallo riga, taglio di sicurezza con flag). Il folio in fondo viene
staccato dal corpo; titoli di sezione (lettera centrata) e note
dell'editor escluse. Nessun LLM: la coda di revisione e' a 44 voci.

## 5. Limiti noti

- 811 "inversioni" alfabetiche = **ordine di stampa reale** del libro
  (accenti à, j/i, esclamazioni in fondo sezione) + restart del
  Supplemento: verificato su casi, non e' un errore del parser.
- Lemmi duplicati (1.361 chiavi): omografi genuini (`àbbacu`/`abbacu`).
- Etimologie solo quando stampate fra parentesi (0,8%): il Traina le
  scrive raramente in quel modo (spesso "dal Lat. …" nel testo: resta
  nel testo, non e' un campo).
- Le locuzioni/proverbi in maiuscolo restano nel testo del senso: non
  sono estratti come sotto-record.
- `pos` null su rimandi e su teste senza categoria stampata.
- Note dell'editor dell'e-book (4) conservate nel testo + flag.

## 6. Mock-up

Lettore web in locale: indice alfabetico completo (56.225 voci), ricerca
lemma/testo (FTS5), scheda voce e **pagina originale con la parola
evidenziata in rosso**.

```bash
.venv/bin/python build_mockup.py            # -> data/mockup.sqlite (66 MB)
.venv/bin/python mockup_server.py --porta 8900
# -> http://127.0.0.1:8900/
```

- `mockup/mockup.html` — design "asciutto": serif per il testo, un solo
  accento rosso scuro, hairline, chiaro/scuro da `prefers-color-scheme`.
- `/api/pagina.jpg?pagina=&testa=&lemma=` renderizza dal **PDF locale** e
  disegna i rettangoli rossi sulle occorrenze della testa (pymupdf
  `search_for` + pixel del pixmap). La scansione archive.org
  (`bub_gb_qIBWAAAAcAAJ`, ed. 1868) ha paginazione diversa (1.180 pp.
  contro 4.797): non e' allineata alle voci, quindi non usata.
- Voce multipagina: frecce `‹ n/N ›` sul facsimile; click su un rimando =
  ricerca del bersaglio.
- Dopo `build_mockup.py` riavviare il server (la connessione SQLite
  tiene il vecchio file).

## 7. Licenza / uso — tutto aperto

- **Codice** (pipeline, mock-up, build): MIT — `LICENSE`.
- **Dataset ed estrazione** (`data/*.jsonl`, `checks/*.json`,
  documentazione): CC BY 4.0 — `CORPUS-LICENSE.md`. Attribuzione:
  Alessio Tartaro (tartarbyte), `github.com/tartarbyte/Dizionario-Siciliano-Italiano-Traina`.
- **Testo del vocabolario**: pubblico dominio (A. Traina, †1911; e-book
  LiberLiber; la scansione Internet Archive è Public Domain Mark 1.0).

## 8. Pubblicazione

- **Repo**: <https://github.com/tartarbyte/Dizionario-Siciliano-Italiano-Traina> (pubblico:
  codice + `data/` con PDF e JSONL — vedi `CORPUS-LICENSE.md`).
- **Sito**: <https://traina-vocabolario.netlify.app> — artefatto statico
  di `build_site.py` (`site/`, non in git).

```bash
# build statica locale (≈4 min: renderizza 4.797 immagini + JSON + rettangoli)
python3 build_site.py            # (nel venv: .venv/bin/python)
netlify deploy --dir site --prod --no-build     # deploy CLI

# oppure build su Netlify a ogni push: nel progetto Netlify
# "traina-vocabolario" -> Settings -> Connect repository -> tartarbyte/Dizionario-Siciliano-Italiano-Traina
# (serve un'autorizzazione GitHub una tantum; poi ogni push su main
#  rigenera e ripubblica il sito, ~5 min, vedi netlify.toml)
```

Il mock-up in locale (API + rendering a richiesta) resta disponibile con
`mockup_server.py --porta 8900` per lo sviluppo.
