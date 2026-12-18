#!/usr/bin/env node
/* Test di regressione del motore di ricerca del sito Traina.
   Zero dipendenze: estrae il blocco "MOTORE-ricerca" da site/index.html e
   lo esegue in Node contro site/data/lemmi.json.

   Uso:  node tests/ricerca.test.cjs
   Prerequisito: site/ costruito  ->  python3 build_site.py [--skip-img]  */
"use strict";
const fs = require("fs");
const path = require("path");
const assert = require("assert");

const root = path.join(__dirname, "..");
const site = path.join(root, "site");

/* --- 1. estrai il motore dal build ------------------------------------- */
const html = fs.readFileSync(path.join(site, "index.html"), "utf8");
const a = html.indexOf("/*MOTORE-ricerca-INIZIO");
const b = html.indexOf("/*FINE-motore-ricerca");
assert(a >= 0, "marcatore d'inizio del motore non trovato in site/index.html");
assert(b > a, "marcatore di fine del motore non trovato in site/index.html");

const M = new Function(
  html.slice(a, b) +
  "\nreturn {esc, normJs, normMap, lemmaHtml, evidenzia, distLim," +
  " preparaLemmi, fuzzyMatch, cercaLocale};")();

/* --- 2. dati ----------------------------------------------------------- */
const lemmi = JSON.parse(fs.readFileSync(path.join(site, "data", "lemmi.json"),
                                        "utf8"));
assert.strictEqual(lemmi.length, 56225,
                   "lemmi.json deve contenere 56.225 voci, trovate " +
                   lemmi.length);
assert.ok(lemmi.every(l => typeof l.c === "string"),
          "ogni lemma deve avere la categoria grammaticale c");
assert.ok(lemmi.every(l => typeof l.n === "number" && typeof l.r === "number"),
          "ogni lemma deve avere n (sensi) e r (rimandi)");

const norm = M.preparaLemmi(lemmi);
const cerca = (q, f) => M.cercaLocale(lemmi, norm, q, f || "", 60);
const inRisultati = (r, pred) => r.voci.some(pred);

/* --- 3. controlli ------------------------------------------------------ */
let n = 0;
const ok = (cond, msg) => { assert.ok(cond, msg); n++; };

/* normalizzazione */
ok(M.normJs("ABBACÒTU") === "abbacotu", "normJs: maiuscole + accenti");
ok(M.normJs("l'abbànu") === "l abbanu", "normJs: apostrofi e accenti");

/* 3.1 un refuso senza accenti trova la voce accentata */
ok(inRisultati(cerca("abbacotu"), v => v.lemma === "abbacòtu"),
   "«abbacotu» deve trovare «abbacòtu»");

/* 3.2 la variante corta trova la voce composta */
ok(inRisultati(cerca("abbagliamentu"),
               v => v.lemma.includes("abbagliamentu")),
   "«abbagliamentu» deve trovare «abbagghiamentu e abbagliamentu»");

/* 3.3 errore di battitura (distanza 1-2) */
ok(inRisultati(cerca("abbabbir"), v => v.lemma === "abbabbiri"),
   "«abbabbir» (errore di battitura) deve trovare «abbabbiri»");
ok(inRisultati(cerca("abbacament"), v => v.lemma === "abbacamentu"),
   "«abbacament» deve trovare «abbacamentu»");

/* 3.4 prefisso prima della sottostringa */
const r4 = cerca("abba");
ok(r4.voci.length === 60 && r4.totale > 60, "«abba» ha piu' di 60 risultati");
ok(r4.voci.every(v => M.normJs(v.lemma).startsWith("abba")),
   "i risultati con prefisso vengono prima di quelli interni");

/* 3.5 query vuota: indice completo */
const r5 = cerca("");
ok(r5.totale === 56225 && r5.voci.length === 60,
   "query vuota -> tutte le voci, prime 60 in lista");

/* 3.6 nessun risultato */
const r6 = cerca("zzzqqq");
ok(r6.totale === 0, "«zzzqqq» non deve avere risultati");

/* 3.7 filtro per categoria grammaticale */
const nv = lemmi.filter(l => l.c === "v").length;
const ns = lemmi.filter(l => l.c === "s").length;
ok(nv > 1000 && ns > 1000, "i filtri devono avere voci (v=" + nv + ", s=" + ns + ")");
ok(cerca("", "v").totale === nv, "filtro «verbi» -> tutte le voci di categoria v");
ok(cerca("", "s").totale === ns, "filtro «sostantivi» -> tutte le voci di categoria s");
ok(cerca("casa", "s").voci.every(v => v.c === "s"),
   "i risultati filtrati devono essere tutti della categoria richiesta");

/* 3.8 evidenziazione del termine cercato */
ok(M.evidenzia("abbacòtu", "abbacotu") === "<mark>abbacòtu</mark>",
   "evidenzia: l'accento non rompe il riscontro");
ok(M.evidenzia("casa", "zzz") === "casa", "evidenzia: nessun riscontro, testo intatto");
ok(M.evidenzia("a<b>", "a") === "<mark>a</mark>&lt;b&gt;",
   "evidenzia: il testo va escapato prima di inserire <mark>");

/* 3.9 lemma con omografo numerato */
ok(M.lemmaHtml("buòno1", "") === "buòno<sup>1</sup>",
   "lemmaHtml: numero d'omografo in apice");
ok(M.lemmaHtml("buòno1", "buono") === "<mark>buòno</mark><sup>1</sup>",
   "lemmaHtml: evidenziazione + apice insieme");

/* 3.10 distanza con tetto */
ok(M.distLim("casa", "cosa", 1) === 1, "distLim: distanza 1");
ok(M.distLim("abc", "xyz", 1) === 2, "distLim: oltre il tetto ritorna max+1");
ok(M.distLim("abbacotu", "abbacotu", 1) === 0, "distLim: stringhe uguali");

/* 3.11 il fuzzy non deve rallentare la ricerca */
const t0 = Date.now();
cerca("abba");
const ms = Date.now() - t0;
ok(ms < 500, "ricerca «abba» in meno di 500 ms (sono stati " + ms + " ms)");

console.log(`OK — ${n} controlli superati su ${lemmi.length} lemmi ` +
            `(ricerca in ${ms} ms)`);
