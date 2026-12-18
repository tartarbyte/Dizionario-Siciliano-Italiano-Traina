# AGENTS.md — come lavorare su questo repo

Guida per agenti (e per chi riprende il lavoro): struttura, comandi,
dove stanno i dati e criteri di accettazione delle modifiche.

## Cos'è

Estrazione automatica e sito di consultazione del *Nuovo vocabolario
siciliano-italiano* di Antonino Traina (Palermo, 1868 ss., testo in
pubblico dominio). Due artefatti indipendenti:

1. **dataset** (`data/*.jsonl`) — versionato, licenza CC BY 4.0;
2. **sito statico** (`site/`) — *non* versionato, rigenerato da
   `build_site.py` a ogni push (GitHub Pages) e a ogni deploy Netlify.

## Struttura

| percorso | ruolo |
|---|---|
| `data/traina_…pdf` | sorgente unica (LiberLiber) |
| `data/pagine.jsonl` | livello 1: righe, bbox, grassetto |
| `data/voci.jsonl` | livello 2: confini di voce |
| `data/voci-strutturate.jsonl` | livello 3: sensi, etimologie, rimandi |
| `data/mockup.sqlite` | DB del mock-up dinamico (non versionato) |
| `extract_spans.py … validate_entries.py` | pipeline dataset (vedi `redo_all.sh`) |
| `build_site.py` | `site/`: HTML, JSON, immagini, robots, sitemap |
| `build_mockup.py`, `mockup_server.py` | mock-up dinamico in locale |
| **`mockup/mockup.html`** | **sorgente unica dell'interfaccia** |
| `site/` | artefatto di build (gitignored) |
| `tests/` | test di regressione e di accessibilità |
| `PROVENANCE.md`, `CORPUS-LICENSE.md` | metodo, misure, licenze |

`site/index.html` è `mockup/mockup.html` + `window.__STATIC__=1` + URL del
deploy: **si modifica sempre il sorgente, mai `site/`**.

## Comandi

```bash
# dataset da zero (lento, ~minuti)
./redo_all.sh

# sito statico completo (render immagini: ~4 minuti, ~370 MB)
.venv/bin/python build_site.py

# iterazione sull'interfaccia: riusa site/img (veloce, senza rettangoli rossi)
.venv/bin/python build_site.py --skip-img

# mock-up dinamico (rendering a richiesta)
.venv/bin/python build_mockup.py
.venv/bin/python mockup_server.py --porta 8899     # -> http://127.0.0.1:8899/

# test
node tests/ricerca.test.cjs        # ricerca (richiede site/ costruito)
# accessibilità: python3 -m http.server 8123 e aprire /tests/a11y.html
```

Deploy: `git push` su `main` → workflow `.github/workflows/pages.yml`
ricostruisce e pubblica su GitHub Pages. **Netlify non è collegato al
repo**: il push NON aggiorna Netlify, va pubblicato dal locale (il CLI
eseguirebbe `build.command` con l'interprete ambientale, senza pymupdf):

```bash
SITE_URL="https://traina-vocabolario-siciliano-italiano.netlify.app/" \
  .venv/bin/python build_site.py    # SITE_URL obbligatorio, sennò canonical/OG/sitemap puntano a GitHub Pages
netlify deploy --dir site --prod --no-build
```

`SITE_URL` (env) decide canonical/Open Graph/JSON-LD/sitemap del deploy;
default = GitHub Pages. Verifica dopo ogni deploy: leggere `index.html`
dal vivo e controllare `rel="canonical"` del proprio host.

## I dati del sito (`site/data/`)

- `stat.json` — `{voci, sensi, rimandi, offset, pw, ph}` (`pw/ph` = punti
  della pagina, per gli attributi `width/height` del facsimile);
- `lemmi.json` — un record per voce:
  `id` (ordine di estrazione), `lemma`, `ini` (lettera d'indice),
  `n` (sensi), `r` (rimandi), `p` (pagine, separate da virgola),
  `c` (categoria grammaticale grezza: **s**ostantivo, **v**erbo,
  **a**ggettivo, **r**avverbio, **o**ltro);
- `voci/<INIZIALE>.json` — schede complete per iniziale, caricate su
  richiesta: `lemma`, `intestazione`, `pos`, `etimologia`, `sensi[]`
  (`definizione`, `parentetici[]`, `citazioni[]`), `rimandi[]`,
  `testo_integrale`, `pagine`, `rettangoli` (evidenziato rosso, in %),
  `flag`, `confidenza*`, `metodo`;
- `img/<pagina>.jpg` — pagine renderizzate dal PDF (90 dpi, q70).

## Criteri di accettazione

Prima di consegnare una modifica al sito, verificare:

| area | criterio |
|---|---|
| accessibilità | `tests/a11y.html` → **0 violazioni axe** su 1280/768/320 px |
| DOM | `< 1000` nodi nella home (indice alfabetico virtualizzato) |
| reflow | nessun overflow orizzontale a 320 px (SC 1.4.10) |
| target | pulsanti e voci dell'indice ≥ 44×44 px sotto i 768 px |
| contrasto | testo normale ≥ 4.5:1 (misurare, non stimare) |
| ricerca | `node tests/ricerca.test.cjs` verde |
| URL | `#voce/<id>` e `#/?q=<termine>` aprono la voce/ricerca giusta |
| SEO | `robots.txt` e `sitemap.xml` presenti in `site/`, `<title>` e meta description aggiornati, JSON-LD valido |
| build | `build_site.py` completa senza errori sia con sia senza `--skip-img` |

Vincoli noti, decisi esplicitamente:

- il sito è una SPA con router ad hash → la sitemap contiene **solo la
  home** (gli URL `#voce/…` non sono indicizzabili come pagine diverse);
- le immagini restano JPEG (nessun WebP/AVIF): sono caricate una alla
  volta in `loading="lazy"`, convertirle aggiunge ~4 minuti di build e
  ~300 MB all'artefatto per un guadagno marginale;
- il caching `immutable` non si usa perché i file non hanno l'hash nel
  nome (vedi `netlify.toml`);
- la modalità «Testo» in statico scarica ~54 MB di `voci/*.json` alla
  prima ricerca (motore lato client, un'unica volta per sessione);
- CSS e JS restano inline in `index.html` (~45 kB), non minificati: la
  compressione la fa già il CDN e il guadagno sarebbe marginale — il
  motore di ricerca è però fra due commenti markerizzati
  (`MOTORE-ricerca-INIZIO` / `FINE`) proprio perché il test possa
  estrarlo;
- i dati non portano metadati di variante locale o dialetto: l'unica
  classificazione disponibile è `pos` (→ campo `c`), quindi il filtro è
  per categoria grammaticale, non per area geografica;
- Lighthouse non gira in CI (richiede Chrome + pacchetto npm): l'audit
  di accessibilità automatizzato è axe-core in `tests/a11y.html`, che
  verifica anche il reflow sui tre viewport.
