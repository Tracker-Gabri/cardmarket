"""Prezzi di mercato TCGplayer (USA) da tcgcsv.com, salvati in centesimi di euro.

Archivio: dati/storico/tcgplayer.npz con ids (prodotto TCGplayer), f (finitura seguita, indice in FINITURE),
giorni (AAAAMMGG), u [prodotto, giorno]. Ogni giorno si aggiunge una colonna. Il passato si importa una volta
sola dagli archivi giornalieri:
    pip install py7zr
    python scripts/tcgplayer.py importa CARTELLA   # file AAAA-MM-GG.7z, vedi strumenti/scarica_archivio_tcg.py
"""
import csv
import io
import json
import os
import sys
import time
import zipfile
from datetime import date, datetime, timezone
from multiprocessing import Pool
from pathlib import Path

import numpy as np

import storico
from comune import GIOCHI, scarica, scarica_json

CATEGORIE = [c for g in GIOCHI.values() for c in g["tcg"]]
# Un prodotto può avere più finiture con prezzi molto diversi. Se ne segue sempre una sola: quella con più giorni
# di prezzi, a parità la prima di quest'elenco. L'ordine non si cambia: l'archivio salva la posizione.
FINITURE = ["Normal", "Holofoil", "Unlimited", "Unlimited Holofoil", "Limited", "1st Edition", "1st Edition Holofoil",
            "Foil", "Reverse Holofoil"]
ORDINE = {f: i for i, f in enumerate(FINITURE)}
FILE = storico.ARCHIVIO / "tcgplayer.npz"


def leggi(risultati, prezzi):
    """Aggiunge a prezzi {(prodotto, finitura): dollari}."""
    for r in risultati:
        if r.get("marketPrice") and r.get("subTypeName") in ORDINE:
            prezzi[r["productId"], ORDINE[r["subTypeName"]]] = r["marketPrice"]


def carica():
    if not FILE.exists():
        return {"ids": np.zeros(0, np.int64), "f": np.zeros(0, np.int8), "giorni": np.zeros(0, np.int64),
                "u": np.zeros((0, 0), np.int32)}
    with np.load(FILE) as f:
        return {k: f[k] for k in f.files}


def salva(a):
    FILE.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(FILE, **a)


def unisci(a, colonne):
    """colonne: {giorno: (chiavi, centesimi)}, chiave = prodotto * 16 + finitura. I prodotti già noti tengono la loro."""
    chiavi, volte = np.unique(np.concatenate([k for k, _ in colonne.values()]), return_counts=True)
    ordine = np.lexsort((chiavi % 16, -volte, chiavi // 16))
    nuovi, primo = np.unique(chiavi[ordine] // 16, return_index=True)
    scelta = chiavi[ordine][primo] % 16
    manca = ~np.isin(nuovi, a["ids"])
    ids, f = np.concatenate([a["ids"], nuovi[manca]]), np.concatenate([a["f"], scelta[manca].astype(np.int8)])
    riga = np.argsort(ids)
    ids, f = ids[riga], f[riga]
    giorni = np.union1d(a["giorni"], list(colonne)).astype(np.int64)
    m = np.zeros((len(ids), len(giorni)), np.int32)
    if a["u"].size:
        m[np.ix_(np.searchsorted(ids, a["ids"]), np.searchsorted(giorni, a["giorni"]))] = a["u"]
    seguite = ids * 16 + f
    for g, (k, v) in colonne.items():
        j = np.searchsorted(giorni, g)
        buone = np.isin(k, seguite)
        m[:, j] = 0
        m[np.searchsorted(seguite, k[buone]), j] = v[buone]
    return {"ids": ids, "f": f, "giorni": giorni, "u": m}


def colonna(prezzi, usd):
    return (np.array([p * 16 + f for p, f in prezzi], np.int64),
            np.array([storico.cent(v / usd) for v in prezzi.values()], np.int32))


def sfoltisci(a):
    tieni = storico.giorni_da_tenere(a["giorni"])
    return {**a, "giorni": a["giorni"][tieni], "u": a["u"][:, tieni]}


def aggiorna(cambio_usd):
    """Prezzi di oggi: una richiesta per set, circa 1.600 in tutto, una volta al giorno."""
    a = carica()
    oggi = int(datetime.now(timezone.utc).strftime("%Y%m%d"))
    if oggi in a["giorni"]:
        print("TCGplayer: già aggiornato oggi")
        return
    prezzi, errori, n = {}, 0, 0
    for c in CATEGORIE:
        for g in scarica_json(f"https://tcgcsv.com/tcgplayer/{c}/groups")["results"]:
            if g["publishedOn"][:10] > date.today().isoformat():
                continue
            try:
                leggi(scarica_json(f"https://tcgcsv.com/tcgplayer/{c}/{g['groupId']}/prices", tentativi=2)["results"], prezzi)
                n += 1
            except RuntimeError:
                errori += 1
                if errori > 60:
                    raise
            time.sleep(0.15)
    if len(prezzi) < 50000:
        raise RuntimeError(f"solo {len(prezzi)} prezzi, giorno non salvato")
    salva(sfoltisci(unisci(a, {oggi: colonna(prezzi, cambio_usd)})))
    print(f"TCGplayer: {len(prezzi)} prezzi da {n} set, {errori} set saltati")


def cambi_storici():
    z = zipfile.ZipFile(io.BytesIO(scarica("https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist.zip")))
    righe = csv.DictReader(io.TextIOWrapper(z.open(z.namelist()[0]), "utf-8"))
    return sorted((r["Date"], float(r["USD"])) for r in righe if r["Date"] >= "2024-01-01")


def apri(f):
    """Prezzi di un archivio giornaliero, letto in memoria: su disco sarebbero migliaia di piccoli file."""
    import py7zr
    from py7zr.io import BytesIOFactory

    with py7zr.SevenZipFile(f) as z:
        nomi = [x for x in z.getnames() if x.endswith("/prices") and int(x.split("/")[1]) in CATEGORIE]
        memoria = BytesIOFactory(100_000_000)
        z.extract(targets=nomi, factory=memoria)
    prezzi = {}
    for b in memoria.products.values():
        b.seek(0)
        leggi(json.loads(b.read())["results"], prezzi)
    return f, prezzi


def importa(cartella):
    cambi = cambi_storici()
    a = carica()
    fatti = set(a["giorni"].tolist())
    file = [f for f in sorted(Path(cartella).glob("*.7z")) if int(f.stem.replace("-", "")) not in fatti]
    colonne = {}
    with Pool(max(1, (os.cpu_count() or 2) // 2)) as p:
        for f, prezzi in p.imap(apri, file):
            usd = [c for d, c in cambi if d <= f.stem][-1]
            colonne[int(f.stem.replace("-", ""))] = colonna(prezzi, usd)
            print(f.stem, len(prezzi), usd, flush=True)
    if colonne:
        a = sfoltisci(unisci(a, colonne))
        salva(a)
    print(len(a["ids"]), "prodotti,", len(a["giorni"]), "giorni,", FILE.stat().st_size // 1024, "KB")


if __name__ == "__main__":
    if sys.argv[1:2] == ["importa"]:
        importa(sys.argv[2])
