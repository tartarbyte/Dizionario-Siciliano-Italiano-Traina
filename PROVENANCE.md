# PROVENANCE — Traina, Nuovo vocabolario siciliano-italiano

Diario del progetto: fonti, date, misure, decisioni, gate.

## Fonte

- File: `data/traina_nuovo_vocabolario_siciliano.pdf` (copia locale di
  `~/Downloads/traina_nuovo_vocabolario_siciliano.pdf`, fornito dal
  proprietario il 18/12/2026).
- E-book **LiberLiber** del *Nuovo vocabolario siciliano-italiano* di
  Antonino Traina: PDF nato digitale (OpenOffice 4.1.7, 2020), **4.797
  pagine A5**, text layer completo, 1 colonna, corpo 14 pt (parole in
  maiuscolo a 10,4 pt).
- Opera di A. Traina (1835-1911): **dominio pubblico**. Nessuno scraping:
  il progetto lavora su un file locale, quindi robots/rate-limit/UA non
  sono applicabili (a differenza di GDLI). Nessun testo esce dal disco.
- In git: codice, documenti, `volumes.json`, **il PDF e i JSONL del
  dataset** e gli esiti del gate in `checks/*.json`. Esclusi solo gli
  artefatti rigenerabili (`site/`, `data/mockup.sqlite`, `logs/`,
  render PNG/PDF del gate). Decisione del proprietario 18/12/2026:
  **progetto interamente pubblico e open** (MIT + CC BY 4.0, testo in
  pubblico dominio; vedi `CORPUS-LICENSE.md`).

## Misure di layout (18/12/2026, su 40-600 pagine campione)

| misura | valore |
|---|---|
| colonne | 1 (nessun gutter) |
| margine testo x0 | 51,1 pt (continuazioni) |
| testa di voce x0 | 65,3 pt (rientro 14 pt) |
| testa bold | 98,4% delle righe-lemma; righe bold totali 40,8% del corpo |
| righe bold NON-testa | solo titoli di sezione (lettera centrata x0≈204, "Supplemento") |
| testata di pagina | assente (nessuna riga sopra y=52) |
| folio | in fondo, centrato = numero di pagina PDF: **coincide su 4.796/4.797** (mancante solo copertina) |
| sillabazione | trattino **hard** a fine riga (`-\n`), nessun soft hyphen |
| prime voci | p. 28 (p. 1-27: copertina, indice, avvertenza) |
| Avvertenza Supplemento | p. 4653-4654 (escluse dal parse); Supplemento A-Z da p. 4655; "FINE" p. 4797 |
| righe corpo | 138.093 |

## Convenzioni misurate (non dedotte)

- POS stampati (600 pagine): `s. m.`, `s. f.`, `s. m. e f.`, `add.`,
  `avv.`, `v. a./intr./n./refl.`, `pron.`, `num.`, `prep.`, `cong.`,
  `part.`, `loc.`, `n.`, `art.`, `agg.`, `dim./dimin.`, `sup.`, `verb.`,
  `accr.`, `pegg.`, `fem.`, `modif.`, `vilif.`, `p.`, `pl.`, `vezz.`,
  `posto avv.`, `modo avv.`, `mod. avv.`, `f. di X`, `T. bot./zool./…`,
  `int.`, `intr. pass.` + rimando `V. X` (maiuscolo).
- Forme di testa: `Lemma. POS` / `Lemma POS` (senza punto) /
  `Lemma, Lemma2 e Lemma3. POS` (virgole) / `Lemma –variante. POS` /
  `Lemma (FONT) POS` / `Lemma (FONT) V. X` / `Lemma. (FONT) POS` /
  `Lemma e derivati. V. X` / `Lemma! Esclamazione…` / lemma iniziale
  minuscolo (`accapunatu. add.`, 3 casi) / lemma su due righe con
  trattino (`…Accravac-` + `cari. v. a.`) / categoria spezzata su due
  righe (`…Abbundantimenti.` + `avv. sup.`).
- Sensi **non numerati**: separati da `||` in linea (89.088 segmenti).
- Parentetici: etimologia `(Gr. …)` rara (438), fonti `(MELI)`,
  `(SCOB.)`, `(PASQ.)`… (3.529), luoghi `(In Licata)` (294), glosse
  (2.681). Classificazione deterministica su `tipo`, testo grezzo
  conservato.
- Locuzioni/proverbi in MAIUSCOLO a corpo 10,4 (non bold): mai teste.
- Note dell'editor dell'e-book (`2 Nel testo: …`): 4 righe, flag
  `nota_editoriale`, testo conservato.

## Decisioni di pubblicazione (18/12/2026)

- Proprietario: tutto pubblico e open — codice, pipeline, script e
  **dataset completo** (`data/*.jsonl` + PDF) su GitHub pubblico.
- Licenza: codice MIT, dataset/documenti CC BY 4.0 (solo attribuzione:
  Alessio Tartaro / tartarbyte), testo Traina in pubblico dominio.
- Hosting: GitHub (`tartarbyte/Dizionario-Siciliano-Italiano-Traina`) + Netlify (build da
  `netlify.toml`, sito statico `build_site.py` -> `site/`); il mock-up
  din locale (`mockup_server.py`) resta per lo sviluppo.
- Le immagini delle pagine e i rettangoli rossi sono **derivati**: si
  rigenerano con `build_site.py` (rettangoli precompilati in
  `rettangoli` per scheda, overlay SVG lato client).

## Decisioni chiave

1. **Raggruppamento righe sul centro y** (tolleranza 6 pt, interlinea
   16,1): con la soglia su y0 le parole maiuscole a 10,4 pt (y0 sfalsato
   di 3,2 pt) finivano come righe separate e rompevano l'ordine di
   lettura. Prima correzione del progetto.
2. **Nessun LLM**: solo regole deterministiche (come GDLI).
3. **Neretto affidabile** (PDF nato digitale, non OCR): testa = bold
   OPPURE rientro ≥ 8 pt, piu' regex di testa. Diversamente da GDLI qui
   il bold NON viene spento: e' l'8% delle righe in piu' catturate.
4. **Il lemma finisce al primo segno di punteggiatura** (classi parola
   senza punti): altrimenti il regex lazy inghiotte il resto della testa
   (`Abbaciurru. V.` diventava lemma+rimando).
5. **Taglio di sicurezza**: riga bold+rientrata+maiuscola non riconosciuta
   = testa comunque, flag `testa_non_riconosciuta` (coda di revisione).
   Recupero a tre stadi: unione per trattino → categoria a cavallo riga →
   taglio di sicurezza.
6. **Niente inventato**: `n` dei sensi e' ordine di stampa (derivato),
   nessun campo che il Traina non stampa.
7. Bug risolti in corsa: `pos.upper().startswith("V.")` catturava tutti
   i verbi come rimando (18,5k rimandi finti); SEP vuoto lasciava la
   coda del lemma dentro il POS (`Su`+`p.`); parentetici aperti
   dall'editor (`(A l'.`); virgole fra varianti; `Arrimazzàta.9`.

## Gate (18/12/2026)

- `make_boundary_check.py --seed 7` → 50 confini stratificati (20 casuali,
  10 rimandi, 8 brevi, 6 senza categoria, 6 multipagina) renderizzati dal
  PDF (`checks/boundary-check.pdf`, 5 fogli).
- **Esito: 50/50 OK** (soglia ≥95%). 10 strisce ri-renderizzate con clip
  stretto perche' la versione ampia mostrava anche la voce precedente
  (voci corte): tutti conformi. Esiti in `checks/boundary-check-results.json`.

## Metriche finali (18/12/2026)

Vedi `logs/summary.txt`. In sintesi: 56.225 voci (stimavamo ~56k dal
conteggio righe bold+rientro), 12.680 rimandi, 89.088 sensi, 0 veri confini
persi (24 falsi positivi del check su righe di definizione non-bold),
811 inversioni alfabetiche = **ordine di stampa reale** (verificato su
p. 31/70/71: il libro stesso stampa `Abbaguttimentu` prima di
`Abaguttìrisi`, `Accentuazioni` prima di `Accentu`; +1 restart del
Supplemento a p. 4655), coda revisione 0,1%.
