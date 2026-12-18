# Nuovo vocabolario siciliano-italiano — estrazione strutturata

Le **56.225 voci** del *Nuovo vocabolario siciliano-italiano* di
**Antonino Traina** (Palermo, 1868 ss.) estratte in modo automatico dal
PDF in pubblico dominio, rese navigabili da un sito con ricerca e
**pagina originale della voce evidenziata in rosso**.

> 🌐 **Sito**: <https://tartarbyte.github.io/Dizionario-Siciliano-Italiano-Traina/>
> · alternativa Netlify: <https://traina-vocabolario-siciliano-italiano.netlify.app>
> 📦 **Dataset**: `data/*.jsonl` in questo repository
> 📜 **Licenza**: codice MIT · dati CC BY 4.0 · testo in pubblico dominio

---

## Il sito

- indice alfabetico completo delle 56.225 voci;
- ricerca per **lemma** e a **testo pieno** nelle definizioni;
- scheda della voce con categorie stampate, sensi, etimologie,
  fonti citate e **rimandi cliccabili**;
- **pagina originale** della voce (resa dal PDF) con la parola
  evidenziata in rosso;
- navigazione `‹ n/N ›` per le voci che si estendono su più pagine;
- chiaro/scuro automatico, nessun tracciamento.

## Il dataset

| | |
|---|---|
| pagine | 4.797 |
| **voci** | **56.225** |
| rimandi `V. X` | 12.680 (14.990 bersagli) |
| sensi (segmenti `\|\|`) | 89.088 |
| etimologie stampate fra parentesi | 438 |
| fonti citate fra parentesi | 3.529 |
| confini verificati a mano | **50 / 50** |
| voci in coda di revisione | 44 (0,08%) |

Tre livelli, tutti in `data/`:

| file | contenuto |
|---|---|
| `pagine.jsonl` | strato grezzo: una riga per pagina del PDF con coordinate, corpo tipografico e grassetto |
| `voci.jsonl` | confini di voce: `lemma`, `intestazione` (testa come stampata), `pos`, `pagine`, `testo_integrale` (**sempre tutto il testo**), `flag`, `confidenza_confini` |
| `voci-strutturate.jsonl` | + `etimologia`, `sensi[]` (segmenti `||` con `parentetici[]` e `citazioni[]`), `rimandi[]`, `confidenza`, `coda_llm` |

I `flag` distinguono fatti strutturali (`rimando`, `testa_senza_categoria`,
`voce_molto_breve`, …) da segnali di revisione (`testa_non_riconosciuta`,
…). Il testo grezzo non viene mai scartato: ogni livello si rigenera
dal PDF.

## Metodo

Solo **regole deterministiche**, nessun modello linguistico: la pagina è
già un record, e le forme tipografiche del libro (grassetto, rientro,
punteggiatura) marcano l'inizio di ogni voce. Le convenzioni reali del
vocabolario (sensi separati da `||`, categorie `s. m.` / `add.` / `v. a.`,
rimandi `V. X`, parentetici per etimologie e fonti) sono state misurate
sul corpus prima di codificarle. La qualità è verificata da:

- controllo automatico di ordine, confini e duplicati (`validate_entries.py`);
- **gate umano**: 50 confini campionati e controllati a mano sulla
  pagina originale → 50/50 (`checks/boundary-check-results.json`);
- coda di revisione residua: 44 voci su 56.225.

Misure, tarature e decisioni complete in [`PROVENANCE.md`](PROVENANCE.md).

## Rigenerare il dataset

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt

./redo_all.sh        # PDF -> pagine -> voci -> strutturate -> controlli
```

```
extract_spans.py      PDF -> pagine.jsonl        (righe, bbox, grassetto)
parse_entries.py      pagine -> voci.jsonl       (confini di voce)
structure_entries.py  voci -> voci-strutturate   (sensi, parentetici, rimandi)
validate_entries.py   controlli di coerenza      summarize_corpus.py  metriche
make_boundary_check.py  fogli del gate umano
```

## Sito statico e mock-up locale

```bash
# sito statico (site/: immagini + JSON + rettangoli rossi precompilati, ~4 min)
.venv/bin/python build_site.py
netlify deploy --dir site --prod --no-build

# mock-up dinamico in locale (rendering a richiesta)
.venv/bin/python build_mockup.py
.venv/bin/python mockup_server.py --porta 8900   # -> http://127.0.0.1:8900/
```

Il sito è l'artefatto di `build_site.py` (non è versionato): lo
ricostruisce e lo pubblica **GitHub Pages a ogni push** (workflow
`.github/workflows/pages.yml`). `netlify.toml` offre lo stesso build
anche su Netlify.

## Licenza e attribuzione

- **Codice** (pipeline, mock-up, build): [MIT](LICENSE).
- **Dataset ed estrazione**: [CC BY 4.0](CORPUS-LICENSE.md) — citazione:
  > Estrazione: Alessio Tartaro (tartarbyte) —
  > `github.com/tartarbyte/Dizionario-Siciliano-Italiano-Traina`,
  > da A. Traina, *Nuovo vocabolario siciliano-italiano* (e-book LiberLiber).
- **Testo del vocabolario**: pubblico dominio (A. Traina, †1911).

## Fonti

- Antonino Traina, *Nuovo vocabolario siciliano-italiano*,
  Palermo, G. P. Lauriel, 1868 ss. — testo da [LiberLiber](https://www.liberliber.it);
- scansione di riferimento: [Internet Archive](https://archive.org/details/bub_gb_qIBWAAAAcAAJ)
  (Public Domain Mark 1.0).
