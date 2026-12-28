"""Scarica da Internet Archive i vecchi listini Cardmarket elencati in strumenti/date_*.txt.

Uso: python strumenti/scarica_archive_org.py CARTELLA   (poi: importa_archive_org.py CARTELLA_PROGETTO CARTELLA)
"""
import gzip
import json
import sys
import time
import urllib.request
from pathlib import Path

cartella = Path(sys.argv[1])
cartella.mkdir(parents=True, exist_ok=True)
for elenco, g in (("date_yugioh.txt", 3), ("date_pokemon.txt", 6)):
    for riga in (x.split()[0] for x in (Path(__file__).parent / elenco).read_text().splitlines() if x.strip()):
        f = cartella / f"{g}_{riga[:8]}.json"
        if f.exists():
            continue
        url = f"https://web.archive.org/web/{riga}id_/https://downloads.s3.cardmarket.com/productCatalog/priceGuide/price_guide_{g}.json"
        for n in range(4):
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "CartePrezzi/1.0", "Accept-Encoding": "gzip"})
                with urllib.request.urlopen(req, timeout=300) as r:
                    b = r.read()
                if b[:2] == b"\x1f\x8b":
                    b = gzip.decompress(b)
                print(f.name, json.loads(b)["createdAt"], flush=True)
                f.write_bytes(b)
                break
            except Exception as e:
                print(f.name, e, flush=True)
                time.sleep(30 * (n + 1))
        time.sleep(4)
