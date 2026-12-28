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

# cm = id gioco Cardmarket, tcg = categorie TCGplayer (via tcgcsv.com), ct = id gioco CardTrader
GIOCHI = {
    "pokemon": {"nome": "Pokémon", "cm": 6, "tcg": [3, 85], "ct": 5},
    "yugioh": {"nome": "Yu-Gi-Oh!", "cm": 3, "tcg": [2], "ct": 4},
    "dragonball": {"nome": "Dragon Ball", "cm": 13, "tcg": [27, 80], "ct": 9},
    "onepiece": {"nome": "One Piece", "cm": 18, "tcg": [68], "ct": 15},
    "magic": {"nome": "Magic", "cm": 1, "tcg": [1], "ct": 1},
    "lorcana": {"nome": "Lorcana", "cm": 19, "tcg": [71], "ct": 18},
    "riftbound": {"nome": "Riftbound", "cm": 22, "tcg": [89], "ct": 22},
    "digimon": {"nome": "Digimon", "cm": 17, "tcg": [63], "ct": 8},
    "starwars": {"nome": "Star Wars Unlimited", "cm": 21, "tcg": [79], "ct": 20},
    "gundam": {"nome": "Gundam", "cm": 24, "tcg": [86], "ct": 23},
    "fab": {"nome": "Flesh and Blood", "cm": 16, "tcg": [62], "ct": 6},
    "vanguard": {"nome": "Vanguard", "cm": 8, "tcg": [16], "ct": 10},
    "finalfantasy": {"nome": "Final Fantasy", "cm": 9, "tcg": [24], "ct": 2},
    "weiss": {"nome": "Weiss Schwarz", "cm": 10, "tcg": [20]},
    "forceofwill": {"nome": "Force of Will", "cm": 7, "tcg": [17], "ct": 3},
    "sorcery": {"nome": "Sorcery", "cm": 25, "tcg": [77], "ct": 24},
    "cyberpunk": {"nome": "Cyberpunk", "cm": 23, "tcg": [92], "ct": 27},
    "battlespirits": {"nome": "Battle Spirits Saga", "cm": 20, "tcg": [72]},
    "wow": {"nome": "World of Warcraft", "cm": 2, "tcg": [13]},
    "destiny": {"nome": "Star Wars Destiny", "cm": 15, "tcg": [26]},
    "spoils": {"nome": "The Spoils", "cm": 5, "tcg": []},
    "mylittlepony": {"nome": "My Little Pony", "cm": 12, "tcg": [38]},
    "dragoborne": {"nome": "Dragoborne", "cm": 11, "tcg": [28]},
}

# Giochi mostrati sul sito e tenuti aggiornati. Per riaccenderne uno basta aggiungerlo qui e in ATTIVI di site/index.html:
# catalogo e storico degli altri restano salvati
ATTIVI = {g: GIOCHI[g] for g in ("pokemon", "yugioh", "onepiece", "dragonball", "magic", "lorcana", "riftbound")}

RE_CODICE = re.compile(r"\(((?:[A-Z]{1,5}\d{0,3}-[A-Z]{0,3}\d{1,4}|\d{1,2}-\d{3})[a-z]?)\)")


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
    n = re.sub(r"\(Delta Species\)|δ\s*Delta Species", " δ ", n)  # stessa carta, due modi di scriverla
    n = re.sub(r"\([^)]*\)|\[[^\]]*\]", " ", n)
    n = re.sub(r"\s-\s[A-Z0-9/-]*\d[A-Z0-9/-]*\s*$", "", n.strip())
    n = n.replace("δ", " delta ").replace("★", " star ")
    n = unicodedata.normalize("NFKD", n).lower().replace("&", "and")
    return re.sub(r"[^a-z0-9]", "", n)


def scrivi(percorso, dati):
    percorso.parent.mkdir(parents=True, exist_ok=True)
    percorso.write_text(json.dumps(dati, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
