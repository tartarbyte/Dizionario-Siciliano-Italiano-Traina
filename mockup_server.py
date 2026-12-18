#!/usr/bin/env python3
"""Server locale del mock-up Traina (solo stdlib + pymupdf).

API:
    GET /                          pagina statica
    GET /api/stat                  metriche
    GET /api/lemmi                 indice alfabetico completo
    GET /api/indice?q=&modo=       ricerca (lemma | testo)
    GET /api/voce?id=              scheda voce
    GET /api/pagina.jpg?pagina=&testa=&lemma=&dpi=
                                   pagina renderizzata dal PDF locale con la
                                   parola evidenziata in ROSSO (rettangoli
                                   disegnati sui pixel del pixmap)

Uso: python3 mockup_server.py [--porta 8899]   -> http://127.0.0.1:8899/
Tutto resta in locale (127.0.0.1).
"""
import argparse
import json
import re
import sqlite3
import unicodedata
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pymupdf

ROOT = Path(__file__).resolve().parent
PDF = ROOT / "data" / "traina_nuovo_vocabolario_siciliano.pdf"
ROSSO = (190, 25, 25)


def norm(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


def bordo(pix, r, dpi):
    """Bordo rosso di ~3 px attorno al rettangolo r (in punti)."""
    s = dpi / 72
    x0 = max(0, int(r.x0 * s))
    y0 = max(0, int(r.y0 * s))
    x1 = min(pix.width - 1, int(r.x1 * s))
    y1 = min(pix.height - 1, int(r.y1 * s))
    t = max(2, int(dpi / 40))
    for k in range(t):
        yy0, yy1 = min(y0 + k, y1), max(y1 - k, y0)
        xx0, xx1 = min(x0 + k, x1), max(x1 - k, x0)
        for x in range(x0, x1 + 1):
            pix.set_pixel(x, yy0, ROSSO)
            pix.set_pixel(x, yy1, ROSSO)
        for y in range(y0, y1 + 1):
            pix.set_pixel(xx0, y, ROSSO)
            pix.set_pixel(xx1, y, ROSSO)


class Handler(BaseHTTPRequestHandler):
    db = None
    doc = None
    _cache = {}

    def log_message(self, *a):
        pass

    def _send(self, code, body, ctype="application/json"):
        if isinstance(body, (dict, list)):
            body = json.dumps(body, ensure_ascii=False).encode("utf-8")
        elif isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", f"{ctype}; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        try:
            self._do_GET()
        except Exception as e:          # mai chiudere la connessione di botto
            import traceback
            traceback.print_exc()
            self._send(500, {"errore": str(e)})

    def _do_GET(self):
        u = urlparse(self.path)
        q = parse_qs(u.query)
        if u.path in ("/", "/mockup.html"):
            f = ROOT / "mockup" / "mockup.html"
            return self._send(200, f.read_text(encoding="utf-8"), "text/html")
        if u.path == "/api/stat":
            n = self.db.execute(
                "SELECT COUNT(*), SUM(n_sensi), SUM(n_rim) FROM voci").fetchone()
            return self._send(200, {"voci": n[0], "sensi": n[1] or 0,
                                    "rimandi": n[2] or 0, "offset": 0})
        if u.path == "/api/voce":
            try:
                vid = int(q.get("id", ["0"])[0])
            except ValueError:
                return self._send(400, {"errore": "id non valido"})
            r = self.db.execute("SELECT json FROM voci WHERE id=?",
                                (vid,)).fetchone()
            if not r:
                return self._send(404, {"errore": "voce non trovata"})
            return self._send(200, json.loads(r[0]))
        if u.path == "/api/lemmi":
            # ini = prima lettera della chiave d'ordine (lemma_norm): le
            # intestazioni di sezione devono essere contigue in quest'ordine
            rows = self.db.execute(
                "SELECT id, lemma, lemma_norm FROM voci "
                "ORDER BY lemma_norm").fetchall()
            return self._send(200, [
                {"id": r[0], "lemma": r[1],
                 "ini": (r[2][:1] or "#").upper()} for r in rows])
        if u.path == "/api/indice":
            return self._indice(q)
        if u.path == "/api/pagina.jpg":
            return self._pagina(q)
        return self._send(404, {"errore": "non trovato"})

    def _indice(self, q):
        testo = (q.get("q", [""])[0] or "").strip()
        modo = q.get("modo", ["lemma"])[0]
        try:
            limite = min(int(q.get("limite", ["60"])[0]), 200)
        except ValueError:
            limite = 60
        colonne = ("v.id, v.lemma, v.n_sensi, v.n_rim, v.pagine")
        if modo == "testo":
            toks = re.findall(r"[0-9A-Za-zÀ-ÖØ-öø-ÿ]+", testo)
            righe = []
            if toks:
                fts = " ".join('"%s"*' % t.replace('"', '""') for t in toks)
                try:
                    righe = self.db.execute(
                        f"SELECT {colonne} FROM ricerca r JOIN voci v "
                        "ON v.id=r.rowid WHERE ricerca MATCH ? "
                        "ORDER BY rank LIMIT ?", (fts, limite)).fetchall()
                except sqlite3.OperationalError:
                    righe = []
        else:
            kn = norm(testo)
            if not kn:
                righe = self.db.execute(
                    f"SELECT {colonne} FROM voci v ORDER BY lemma_norm LIMIT ?",
                    (limite,)).fetchall()
            else:
                righe = self.db.execute(
                    f"SELECT {colonne} FROM voci v WHERE v.lemma_norm LIKE ? "
                    "ORDER BY v.lemma_norm LIMIT ?",
                    (kn + "%", limite)).fetchall()
                if not righe:
                    righe = self.db.execute(
                        f"SELECT {colonne} FROM voci v WHERE v.lemma_norm LIKE ? "
                        "ORDER BY v.lemma_norm LIMIT ?",
                        ("%" + kn + "%", limite)).fetchall()
        out = [{"id": r[0], "lemma": r[1], "n_sensi": r[2], "n_rim": r[3],
                "pagine": r[4]} for r in righe]
        return self._send(200, {"q": testo, "modo": modo, "totale": len(out),
                                "voci": out})

    def _pagina(self, q):
        """Pagina renderizzata con la parola della voce evidenziata in rosso."""
        try:
            pagina = int(q.get("pagina", ["0"])[0])
            dpi = max(80, min(200, int(q.get("dpi", ["120"])[0])))
        except ValueError:
            return self._send(400, {"errore": "parametri non validi"})
        if not 1 <= pagina <= self.doc.page_count:
            return self._send(404, {"errore": "pagina non trovata"})
        testa = (q.get("testa", [""])[0] or "").strip()
        lemma = (q.get("lemma", [""])[0] or "").strip()
        key = (pagina, testa, lemma, dpi)
        if key not in self._cache:
            page = self.doc[pagina - 1]
            pix = page.get_pixmap(dpi=dpi, alpha=False)
            rects = []
            for term in (testa, lemma):
                if term:
                    rects = page.search_for(term)
                    if rects:
                        break
            for r in rects[:12]:
                bordo(pix, r, dpi)
            data = pix.tobytes("jpeg", jpg_quality=75)
            if len(self._cache) > 40:
                self._cache.pop(next(iter(self._cache)))
            self._cache[key] = data
        data = self._cache[key]
        self.send_response(200)
        self.send_header("Content-Type", "image/jpeg")
        self.send_header("Cache-Control", "max-age=3600")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--porta", type=int, default=8899)
    args = ap.parse_args()
    Handler.db = sqlite3.connect(str(ROOT / "data" / "mockup.sqlite"),
                                 check_same_thread=False)
    Handler.doc = pymupdf.open(str(PDF))
    srv = ThreadingHTTPServer(("127.0.0.1", args.porta), Handler)
    print(f"mock-up Traina: http://127.0.0.1:{args.porta}/")
    srv.serve_forever()


if __name__ == "__main__":
    main()
