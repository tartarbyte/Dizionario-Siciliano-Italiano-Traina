# Spec — modifiche versione web (ricerca, filtri, brand, estratto PDF)

Spec contestualizzata allo **stato reale di sviluppo al 18/12/2026**
(HEAD `3886e13`, working tree pulito). Ogni affermazione sullo stato attuale
è stata verificata su codice o su build/deploy reali, non dedotta.

---

## 1. Stato attuale verificato

### 1.1 Architettura (per chi implementa)

| pezzo | ruolo |
|---|---|
| `mockup/mockup.html` | **sorgente unica** dell'interfaccia (1091 righe: HTML+CSS+JS inline) |
| `build_site.py` | genera `site/`: `index.html` (= mockup + `window.__STATIC__=1`), `data/lemmi.json`, `data/voci/<A-Z>.json`, `data/stat.json`, `img/<n>.jpg`, robots, sitemap |
| `site/` | artefatto gitignored; CI (`.github/workflows/pages.yml`) e `netlify.toml` lo ricostruiscono a ogni push |
| `mockup_server.py` + `build_mockup.py` | mock-up dinamico di sviluppo (SQLite + rendering richiesto) — condivide lo stesso `mockup.html` |
| `tests/ricerca.test.cjs` | test del motore: **estrae il blocco markerizzato** `MOTORE-ricerca-INIZIO…FINE` da `site/index.html` e lo esegue in Node |
| `tests/a11y.html` | axe-core + reflow su `site/index.html` a 1280/768/320 px |

Router SPA su hash: `#/` = elenco/indice, `#voce/<id>` = scheda,
`#/?q=<termine>` = ricerca (oggi anche `&modo=lemma|testo`).

### 1.2 Verifiche fatte (18/12/2026)

- **Estratto PDF**: aperto `#voce/500` sul build locale **e** su
  `https://tartarbyte.github.io/…/`: `img/65.jpg` caricata (525×744), 1
  `<rect>` rosso sovrapposto, aside non nascosta. Copertura dati:
  **56.225/56.225 voci hanno `rettangoli` e `pagine`** (57.492 voci
  evidenziate su 4.797 pagine; build log: `4797 immagini, 57492 evidenziate,
  381 MB, 216s`). Anche Netlify serve markup, immagini e rettangoli.
  Layout del facsimile (aggiornato dalla modifica «sempre visibile»):
  `>1080px` colonna 3 sticky; `769–1080px` **sopra la scheda** (sempre
  visibile, nessun pulsante, DOM spostato prima di `<main>` da
  `posizionaFacsimile()`); `≤768px` nascosto dietro il pulsante
  «Mostra facsimile» in testa alla scheda (tap → apre e scorre all'immagine).
- **Filtri grammaticali**: barra `.filtri` (Tutti/Sostantivi/Verbi/
  Aggettivi/Avverbi) presente e attiva **solo in statico** — nel mock-up
  dinamico `haC=false` (l'`/api/lemmi` dinamico non torna `c`) quindi la
  barra è nascosta, e il server non riceve comunque il parametro.
- **Ricerca «Testo»**: in statico `caricaTutte()` scarica **tutti** i
  `data/voci/*.json` (~54 MB, una volta a sessione) e filtra su
  `testo_integrale`; nel dinamico è un indice **FTS5 `ricerca`** su
  lemma+definizioni+parentetici+rimandi (`build_mockup.py` righe 31-32,
  61-62). Guardia `min 3 caratteri` in `apiIndice`.
- **Brand**: `<h1 class="testata">Traina <span>…</span></h1>`
  (`mockup.html:311`) **non** è cliccabile.
- **Placeholder attuale**: «Cerca un lemma» (cambia in «Cerca nel testo…»
  in modalità testo via `setModo`).

### 1.3 Dove tocca ogni richiesta

| # | richiesta | stato attuale (verificato) |
|---|---|---|
| 1 | estratto PDF nella scheda | **implementato e funzionante** (vedi 1.2); comportamento concordato il 18/12/2026 e applicato: snapshot **sempre visibile** aprendo una voce sul web (colonna destra >1080px, sopra la scheda 769–1080px), pulsante «Mostra facsimile» **solo su mobile** (≤768px) |
| 2 | filtri grammaticali | presenti in UI (markup, CSS, stato `filtro`, `haC`) e nel motore (`cercaLocale`, `fuzzyMatch`, `simili`), nel dato (`lemmi.json` campo `c`, `build_site.py:classe()`), nel test (§3.7), nei docs (`AGENTS.md`) |
| 3 | brand → home | `<h1>` non è link, nessun handler |
| 4 | ricerca solo lemma | esiste ancora la modalità testo (statico + FTS5 dinamico); nessun altro campo è indicizzato per la ricerca (i lemmi sono l'unico indice) |
| 5 | selettore Lemma/Testo | presente: `.modi` (2 bottoni), variabile `modo`, `setModo`, parametro `&modo=` nell'hash |

---

## 2. Requisiti

### P1 — Estratto PDF nella scheda voce (solo web)

**Stato: implementato e funzionante** (copertura rettangoli 100%, verificata)
+ **comportamento concordato applicato il 18/12/2026**:

- `>1080px`: colonna 3 sticky (invariato);
- `769–1080px`: il facsimile sta **sopra la scheda**, sempre visibile senza
  scrollare — CSS `@media (max-width:1080px)` con righe esplicite
  (facsimile riga 3, `main` riga 4, indice `grid-row: 2 / span 3`) e
  `posizionaFacsimile()` in JS che sposta l'`<aside>` prima di `<main>`
  (ordine DOM = ordine visivo), richiamata in `disegnaVoce()` e sull'`resize`;
- `≤768px`: tutto incolonnato, facsimile dietro il pulsante
  «Mostra facsimile» (tap → `.aperta` + `scrollIntoView`).

Nessuna rigenerazione dati/asset necessaria. La voce resta **solo web**: il
mock-up dinamico ha lo stesso comportamento via `/api/pagina.jpg`, va
lasciato com'è.

Vincolo: se in futuro si rigenera `site/`, **non usare `--skip-img` per
cambiare i dati** — la flag salta anche il calcolo dei rettangoli rossi
(`build_site.py` righe 95-103 e 121-126): un rebuild con `--skip-img`
produrrebbe un sito con immagini ma *senza* evidenziati rossi.

### P2 — Rimuovere i filtri grammaticali

Eliminare **filtro, non informazione**: le etichette grammaticali dentro la
scheda (`.cat` da `intestazione`, campo `pos`) restano invariate.

`mockup/mockup.html`:

- markup: `<div class="filtri" id="filtri">…</div>` (righe 332-339);
- CSS: `.filtri…` (righe 111-116) e la regola mobile
  `.filtri button{min-height:44px…}` (riga 280);
- stato: `let filtro` (376), `let haC` (384);
- motore (blocco markerizzato!): parametri `filtro` in `fuzzyMatch` (462,
  466) e `cercaLocale` (476, 481, 486, 495) — **cambio di firma**;
- `simili()` (819, 825), `disegnaIndice()` titolo/conteggio (788-789),
  `staticApi` passaggio a `cercaLocale` (576);
- `setModo`: rimuovere la riga `$("#filtri").hidden = …` (1011) — vedi P5
  per l'eliminazione totale di `setModo`;
- listener `[data-filtro]` (1048-1053);
- `avvio()`: `setModo(modo, false)` va aggiornato (1083).

`build_site.py`: rimuovere `classe()` (61-75) e il campo `"c"` nel record
`lemmi` (165) → **rigenerare `data/lemmi.json`** (vedi §3).

`tests/ricerca.test.cjs`: rimuovere §3.7 (righe 81-88) e l'assert sul campo
`c` (righe 34-35); aggiornare la chiamata `cercaLocale(lemmi, norm, q, 60)`.

Docs: `AGENTS.md` — schema `lemmi.json` senza `c` (66-70), rimuovere il
vincolo «filtro per categoria grammaticale» (110-112).

**Fuori perimetro**: `pos`, `intestazione`, etichette «s.m.»/«v. a.» nella
scheda; dataset (`data/*.jsonl`).

### P3 — Click su «Traina» → home

- Markup: il testo del brand diventa link **senza cambiare l'`<h1>`**
  (l'h1 visibile è requisito a11y già soddisfatto):
  `<h1 class="testata"><a href="#/">Traina</a> <span>· vocabolario…</span></h1>`.
- Comportamento (handler `vaiAllaHome()` su click, `preventDefault` + gestione
  esplicita, così funziona anche quando l'hash è già `#/` e `hashchange` non
  scatta):
  1. svuotare `#q` e chiudere i suggerimenti;
  2. azzerare `ultimaQ`, mostrare l'elenco (`mostraElenco`), nascondere il
     facsimile, `segnaCorrente(null)`;
  3. rifare la query vuota → indice alfabetico completo;
  4. `window.scrollTo(0,0)`;
  5. portare l'hash a `#/` (replaceState, evitare doppio `#/`).
- Deve funzionare **anche dalla scheda voce** (stato `voceAperta` resettato).
- Tenere `href="#/"` reale: click centrale/apertura in nuova scheda resta
  navigabile.

### P4 — Ricerca solo sul lemma

Eliminare ogni ricerca full-text su definizioni/sensi/rimandi e gli indici
derivati ad essa:

`mockup/mockup.html`:

- `staticApi("/api/indice")`: rimuovere il ramo `modo === "testo"` (566-574),
  la lettura del parametro `modo`, e di conseguenza `caricaTutte()` (525-533),
  `_tutte` e `rigaRisultato()` (534-537, usato solo da quel ramo);
- `apiIndice(q, md)` → `apiIndice(q)`: rimuovere guardia `min3`, messaggi
  «caricamento dell'indice testuale…»/«ricerca nel testo…» (589-599);
- `disegnaIndice()`: rimuovere il ramo `nota === "min3"` con titolo
  «Ricerca nel testo delle definizioni» (778-785);
- rimanenze di `modo` in `routing()` (982), `syncHash()` (990),
  `aggiornaRisultati()` (996) → vedi P5.

`mockup_server.py` (mock-up dinamico, condivide l'UI): rimuovere il ramo
`modo == "testo"` di `_indice` (124, 130-141, 160) e aggiornare la docstring
(riga 8).

`build_mockup.py`: rimuovere la tabella FTS5 `ricerca` (31-32), gli INSERT
(61-62) e l'`optimize` (64) + docstring (6); rigenerare
`data/mockup.sqlite` (solo sviluppo, non versionato).

**Campi da tenere**: `testo_integrale` resta nei dati — è mostrato in
«Dati di estrazione» (`<pre>` in `disegnaVoce`) e fa parte del dataset; si
rimuove **l'uso per la ricerca**, non il campo. `lemmi.json` resta com'è
(è l'indice dei lemma, non della definizione).

### P5 — Nessun selettore «Lemma» / «Testo»

- Markup: `<div class="modi" role="group" aria-label="Campo di ricerca">…</div>`
  (326-329); CSS `.modi…` (107-110) e regola mobile `.modi button…` (281);
- stato `let modo` (375); `setModo()` (1005-1013) eliminata → in `avvio()`
  inizializzare solo placeholder/label una tantum;
- `syncHash()`: solo `#/?q=…` (niente `&modo=`);
- `routing()`: non leggere più `p.get("modo")` — le URL legacy
  `#/?q=x&modo=testo` devono **aprire la ricerca per lemma senza errori**
  (URLSearchParams ignora il parametro extra);
- **etichetta campo**: placeholder + `aria-label` fissi a
  «Cerca un lemma…» (con puntini di sospensione, come richiesto; l'h2
  «Ricerca» resta);
- la riga `.searchrow` resta, con `#conteggio` (aria-live) come unico
  contenuto.

---

## 3. Dati, build, test, docs

- **Rigenerazione**: la rimozione di `c` richiede solo `lemmi.json`.
  Percorso sicuro: rebuild completo `.venv/bin/python build_site.py`
  (~216 s, 381 MB — fa anche il passaggio sui rettangoli, che resta
  invariato). Alternativa veloce: script puntuale che riscrive
  `lemmi.json` senza `c` (i record `voci/*.json` non contengono `c`).
  **Mai** `--skip-img` per un cambio dati (perde i rettangoli, vedi P1).
- **Test**: `node tests/ricerca.test.cjs` deve restare verde dopo
  l'aggiornamento delle firme. Aggiunte consigliate:
  - un termine che compare **solo** in una definizione (mai come lemma)
    → `totale === 0` (prova del P4);
  - `lemmi.json` senza campo `c` (prova del P2);
  - apertura di `#/?q=…&modo=testo` senza eccezioni (prova del P5).
- **Accessibilità**: rifare `tests/a11y.html` → 0 violazioni axe su
  1280/768/320 px; la rimozione di bottoni riduce il DOM (budget <1000 nodi
  in home: verificare comunque).
- **Docs**: `AGENTS.md` (schema `lemmi.json`, vincolo «Testo ~54 MB» riga
  103-104, vincolo filtro 110-112), `README.md` se cita la modalità testo,
  docstring di `mockup_server.py` e `build_mockup.py`.

## 4. Ordine di esecuzione

1. **P5 + P4 insieme** (selettore e motore sono lo stesso pezzo di codice:
   `modo` governa entrambi) → poi build `--skip-img` + test;
2. **P2** (filtri: UI → motore → `build_site.py` → `lemmi.json` → test);
3. **P3** (brand → home, indipendente);
4. **P1** (indipendente: solo verifica + criterio di non regressione).

Dopo ogni step: `node tests/ricerca.test.cjs` verde e build completa
senza errori (con e senza `--skip-img`).

## 5. Criteri di accettazione

- [ ] Aprendo una voce (build locale e deploy), la pagina del PDF con il
      lemma in rosso è visibile — **già verificato il 18/12/2026, da
      mantenere** (P1);
- [ ] nessun filtro grammaticale in UI (nessun `.filtri`, nessun
      `data-filtro`, nessuno stato `filtro`/`haC`) né nella logica di
      ricerca (`cercaLocale`/`fuzzyMatch` senza parametro filtro,
      `lemmi.json` senza `c`) — le etichette «s.m.» ecc. nella scheda
      restano (P2);
- [ ] click su «Traina» da qualsiasi vista (elenco, ricerca, scheda) →
      home pulita: campo vuoto, risultati azzerati, scroll in cima, hash `#/` (P3);
- [ ] la ricerca restituisce match **solo sul lemma**: un termine presente
      solo in una definizione dà 0 risultati; nessun ramo `testo` in UI,
      server o build; FTS5 rimosso (P4);
- [ ] nessun selettore «Lemma/Testo»; una sola modalità; placeholder/label
      «Cerca un lemma…»; URL legacy con `&modo=` non rompono nulla (P5);
- [ ] gate standard: axe 0 violazioni · reflow 320 px · DOM <1000 nodi ·
      `node tests/ricerca.test.cjs` verde · `#voce/<id>` e `#/?q=` funzionanti.

## 6. Fuori perimetro

Pipeline dataset (`extract/parse/structure/validate`), immagini/rettangoli,
formato JPEG, canonical/sitemap/JSON-LD, router hash, budget DOM/CSS inline,
mock-up dinamico **oltre** la rimozione del ramo `testo` (condivide
l'UI, quindi P2-P5 si applicano anche lì per necessità, non per scelta).
