"""Prezzi di mercato TCGplayer (USA) da tcgcsv.com, salvati in centesimi di euro.

Archivio: dati/storico/tcgplayer.npz con ids (prodotto TCGplayer), giorni (AAAAMMGG), u [prodotto, giorno].
Ogni giorno si aggiunge una colonna. Il passato si importa una volta sola dagli archivi giornalieri:
    pip install py7zr
    python scripts/tcgplayer.py importa CARTELLA   # file AAAA-MM-GG.7z scaricati da tcgcsv.com/archive
"""
import csv
import io
import json
import sys
import time
import zipfile
from datetime import date, datetime, timezone
from pathlib import Path

import numpy as np

import storico
from comune import GIOCHI, scarica, scarica_json

CATEGORIE = [c for g in GIOCHI.values() for c in g["tcg"]]
# Un prodotto può avere più finiture: si segue sempre la prima disponibile in quest'ordine
FINITURE = ["Normal", "Holofoil", "Unlimited", "Unlimited Holofoil", "Limited", "1st Edition", "1st Edition Holofoil",
            "Foil", "Reverse Holofoil"]
ORDINE = {f: i for i, f in enumerate(FINITURE)}
FILE = storico.ARCHIVIO / "tcgplayer.npz"


def leggi(risultati, prezzi):
    """Aggiunge a prezzi {prodotto: (ordine finitura, dollari)}."""
    for r in risultati:
        v = r.get("marketPrice")
        if v:
            o = ORDINE.get(r.get("subTypeName"), 99)
            if r["productId"] not in prezzi or o < prezzi[r["productId"]][0]:
                prezzi[r["productId"]] = (o, v)


def carica():
    if not FILE.exists():
        return {"ids": np.zeros(0, np.int64), "giorni": np.zeros(0, np.int64), "u": np.zeros((0, 0), np.int32)}
    with np.load(FILE) as f:
        return {k: f[k] for k in f.files}


def salva(a):
    FILE.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(FILE, **a)


def unisci(a, colonne):
    """colonne: {giorno: {prodotto: centesimi}}"""
    ids = np.union1d(a["ids"], np.fromiter({p for c in colonne.values() for p in c}, np.int64))
    giorni = np.union1d(a["giorni"], list(colonne)).astype(np.int64)
    m = np.zeros((len(ids), len(giorni)), np.int32)
    if a["u"].size:
        m[np.ix_(np.searchsorted(ids, a["ids"]), np.searchsorted(giorni, a["giorni"]))] = a["u"]
    for g, c in colonne.items():
        j = np.searchsorted(giorni, g)
        m[:, j] = 0
        m[np.searchsorted(ids, np.fromiter(c, np.int64)), j] = np.fromiter(c.values(), np.int32)
    return {"ids": ids, "giorni": giorni, "u": m}


def sfoltisci(a):
    tieni = storico.giorni_da_tenere(a["giorni"])
    return {"ids": a["ids"], "giorni": a["giorni"][tieni], "u": a["u"][:, tieni]}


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
    salva(sfoltisci(unisci(a, {oggi: {p: storico.cent(v / cambio_usd) for p, (_, v) in prezzi.items()}})))
    print(f"TCGplayer: {len(prezzi)} prezzi da {n} set, {errori} set saltati")


def cambi_storici():
    z = zipfile.ZipFile(io.BytesIO(scarica("https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist.zip")))
    righe = csv.DictReader(io.TextIOWrapper(z.open(z.namelist()[0]), "utf-8"))
    return sorted((r["Date"], float(r["USD"])) for r in righe if r["Date"] >= "2024-01-01")


def importa(cartella):
    import py7zr

    cambi = cambi_storici()
    fatti = set(carica()["giorni"].tolist())
    colonne = {}
    for f in sorted(Path(cartella).glob("*.7z")):
        g = int(f.stem.replace("-", ""))
        if g in fatti:
            continue
        lavoro = f.with_suffix("")
        with py7zr.SevenZipFile(f) as z:
            nomi = [x for x in z.getnames() if x.endswith("/prices") and int(x.split("/")[1]) in CATEGORIE]
            z.extract(lavoro, targets=nomi)
        prezzi = {}
        for x in lavoro.rglob("prices"):
            leggi(json.loads(x.read_text(encoding="utf-8"))["results"], prezzi)
            x.unlink()
        usd = [c for d, c in cambi if d <= f.stem][-1]
        colonne[g] = {p: storico.cent(v / usd) for p, (_, v) in prezzi.items()}
        print(f.stem, len(prezzi), usd, flush=True)
    a = sfoltisci(unisci(carica(), colonne))
    salva(a)
    print(len(a["ids"]), "prodotti,", len(a["giorni"]), "giorni")


if __name__ == "__main__":
    if sys.argv[1:2] == ["importa"]:
        importa(sys.argv[2])
