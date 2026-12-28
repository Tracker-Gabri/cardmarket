"""Scarica da tcgcsv.com un archivio prezzi TCGplayer a settimana, dal più recente a febbraio 2024.

Uso: python strumenti/scarica_archivio_tcg.py CARTELLA   (poi: python scripts/tcgplayer.py importa CARTELLA)
Gli archivi non cambiano mai e il sito chiede di scaricarli una volta sola: i file già presenti si saltano,
quindi se si interrompe basta rilanciarlo.
"""
import sys
import time
import urllib.error
import urllib.request
from datetime import date, timedelta
from pathlib import Path

PRIMO = date(2024, 2, 8)  # inizio dell'archivio
PAUSA = 30  # con pause più brevi il sito risponde 429 dopo una dozzina di file
ATTESA = 660  # il blocco dura 10 minuti


def prendi(x):
    """Byte dell'archivio di quel giorno, None se non esiste."""
    req = urllib.request.Request(f"https://tcgcsv.com/archive/tcgplayer/prices-{x}.ppmd.7z",
                                 headers={"User-Agent": "CartePrezzi/1.0"})
    for n in range(4):
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                b = r.read()
            if b[:2] == b"7z":
                return b
            print(x, "non è un archivio 7z", flush=True)
            return None
        except urllib.error.HTTPError as e:
            print(x, e.code, flush=True)
            if e.code in (403, 404):
                return None
            time.sleep(ATTESA if e.code == 429 else 60)
        except OSError as e:
            print(x, e, flush=True)
            time.sleep(60)
    sys.exit("Il sito non risponde: rilanciare più tardi, i file già scaricati restano")


cartella = Path(sys.argv[1])
cartella.mkdir(parents=True, exist_ok=True)
nuovi, mancanti = 0, []
for n in reversed(range(((date.today() - PRIMO).days - 1) // 7 + 1)):
    d = PRIMO + timedelta(7 * n)
    vicini = (d, d + timedelta(1))  # se manca un giorno si prende il successivo
    if any((cartella / f"{x}.7z").exists() for x in vicini):
        continue
    for x in vicini:
        b = prendi(x)
        time.sleep(PAUSA)
        if b:
            (cartella / f"{x}.7z").write_bytes(b)
            nuovi += 1
            print(x, len(b), flush=True)
            break
    else:
        mancanti.append(str(d))
print(nuovi, "scaricati, mancanti:", mancanti)
