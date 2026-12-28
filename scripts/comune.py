"""Funzioni e costanti condivise dagli script."""
import html
import json
import re
import time
import unicodedata
import urllib.request
from functools import lru_cache
from pathlib import Path

RADICE = Path(__file__).resolve().parent.parent
CATALOGO = RADICE / "dati" / "catalogo"
SITO = RADICE / "site" / "dati"
UA = "CartePrezzi/1.0"

# cm = id gioco Cardmarket, tcg = categorie TCGplayer (via tcgcsv.com)
GIOCHI = {
    "pokemon": {"nome": "Pokémon", "cm": 6, "tcg": [3, 85]},
    "yugioh": {"nome": "Yu-Gi-Oh!", "cm": 3, "tcg": [2]},
    "dragonball": {"nome": "Dragon Ball", "cm": 13, "tcg": [27, 80]},
    "onepiece": {"nome": "One Piece", "cm": 18, "tcg": [68]},
}

RE_CODICE = re.compile(r"\(([A-Z]{1,5}\d{0,3}-[A-Z]{0,3}\d{1,4}[a-z]?)\)")


def scarica(url, tentativi=4, headers=None, dati=None):
    """GET/POST con qualche tentativo; restituisce i byte."""
    errore = None
    for n in range(tentativi):
        try:
            req = urllib.request.Request(url, data=dati, headers={"User-Agent": UA, **(headers or {})})
            with urllib.request.urlopen(req, timeout=180) as r:
                return r.read()
        except Exception as e:  # rete instabile: si riprova
            errore = e
            if getattr(e, "code", None) in (400, 401, 403, 404):
                break
            time.sleep(3 * (n + 1))
    raise RuntimeError(f"Scaricamento fallito: {url.split('?')[0]} ({errore})")


def scarica_json(url, **k):
    return json.loads(scarica(url, **k))


@lru_cache(maxsize=None)  # i listini cambiano una volta al giorno
def cardmarket(tipo, gioco):
    nome = {"prodotti": f"productList/products_singles_{gioco}", "prezzi": f"priceGuide/price_guide_{gioco}"}[tipo]
    chiave = {"prodotti": "products", "prezzi": "priceGuides"}[tipo]
    d = scarica_json(f"https://downloads.s3.cardmarket.com/productCatalog/{nome}.json")
    return d[chiave], d.get("createdAt")


def pulisci(nome):
    """Nome leggibile: via entità HTML, codice carta, attacchi e indicazioni di gioco."""
    n = html.unescape(html.unescape(nome)).replace("\\", "")
    n = RE_CODICE.sub("", n)
    n = re.sub(r'"{2,}', '"', n)
    n = re.sub(r"\s*\[(Fusion World|Masters)\]", "", n)
    n = re.sub(r"\s+", " ", n).strip()
    if " // " in n:
        a, b = n.split(" // ", 1)
        if a == b:
            n = a
    return n


def codice(nome):
    m = RE_CODICE.search(html.unescape(nome))
    return m[1] if m else ""


def norm(nome):
    """Chiave di confronto: senza parentesi, accenti e punteggiatura."""
    n = html.unescape(html.unescape(nome))
    n = re.sub(r"\([^)]*\)|\[[^\]]*\]", " ", n)
    n = re.sub(r"\s-\s[A-Z0-9/-]*\d[A-Z0-9/-]*\s*$", "", n.strip())
    n = n.replace("δ", " delta ").replace("★", " star ")
    n = unicodedata.normalize("NFKD", n).lower().replace("&", "and")
    return re.sub(r"[^a-z0-9]", "", n)


def scrivi(percorso, dati):
    percorso.parent.mkdir(parents=True, exist_ok=True)
    percorso.write_text(json.dumps(dati, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
