"""Prezzi di mercato TCGplayer (USA) da tcgcsv.com, salvati in centesimi di euro.

Archivio: un file per gioco, dati/storico/tcg/<gioco>.npz, con ids (prodotto TCGplayer), f (finitura seguita, indice in FINITURE),
giorni (AAAAMMGG), u [prodotto, giorno]. Ogni giorno si aggiunge una colonna. Il passato si importa una volta
sola dagli archivi giornalieri:
    pip install py7zr
    python scripts/tcgplayer.py importa CARTELLA [gioco ...]   # file AAAA-MM-GG.7z, vedi strumenti/scarica_archivio_tcg.py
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
from comune import ATTIVI, GIOCHI, scarica, scarica_json

CATEGORIE = {c: slug for slug, g in GIOCHI.items() for c in g["tcg"]}
# Un prodotto può avere più finiture con prezzi molto diversi. Se ne segue sempre una sola: quella con più giorni
# di prezzi, a parità la prima di quest'elenco. L'ordine non si cambia: l'archivio salva la posizione.
FINITURE = ["Normal", "Holofoil", "Unlimited", "Unlimited Holofoil", "Limited", "1st Edition", "1st Edition Holofoil",
            "Foil", "Reverse Holofoil"]
ORDINE = {f: i for i, f in enumerate(FINITURE)}
CARTELLA = storico.ARCHIVIO / "tcg"


def leggi(risultati, prezzi):
    """Aggiunge a prezzi {(prodotto, finitura): dollari}."""
    for r in risultati:
        if r.get("marketPrice") and r.get("subTypeName") in ORDINE:
            prezzi[r["productId"], ORDINE[r["subTypeName"]]] = r["marketPrice"]


def carica(slug):
    p = CARTELLA / f"{slug}.npz"
    if not p.exists():
        return {"ids": np.zeros(0, np.int64), "f": np.zeros(0, np.int8), "giorni": np.zeros(0, np.int64),
                "u": np.zeros((0, 0), np.int32)}
    with np.load(p) as f:
        return {k: f[k] for k in f.files}


def salva(slug, a):
    CARTELLA.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(CARTELLA / f"{slug}.npz", **a)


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
    """Prezzi di oggi: una richiesta per set, circa 4.000 in tutto, una volta al giorno."""
    oggi = int(datetime.now(timezone.utc).strftime("%Y%m%d"))
    for slug, g in ATTIVI.items():
        a = carica(slug)
        if not g["tcg"] or oggi in a["giorni"]:
            continue
        prezzi, errori, n = {}, 0, 0
        try:
            for c in g["tcg"]:
                for x in scarica_json(f"https://tcgcsv.com/tcgplayer/{c}/groups")["results"]:
                    if x["publishedOn"][:10] > date.today().isoformat():
                        continue
                    n += 1
                    try:
                        leggi(scarica_json(f"https://tcgcsv.com/tcgplayer/{c}/{x['groupId']}/prices", tentativi=2)["results"], prezzi)
                    except RuntimeError:
                        errori += 1
                    time.sleep(0.15)
        except RuntimeError as e:
            print(f"::warning::TCGplayer {slug}: {e}")
            continue
        prima = int((a["u"][:, -1] > 0).sum()) if a["u"].size else 0
        if not prezzi or errori > 0.1 * n or len(prezzi) < 0.8 * prima:
            print(f"::warning::TCGplayer {slug}: solo {len(prezzi)} prezzi e {errori} set saltati, giorno non salvato")
            continue
        salva(slug, sfoltisci(unisci(a, {oggi: colonna(prezzi, cambio_usd)})))
        print(f"TCGplayer {slug}: {len(prezzi)} prezzi, {errori} set saltati su {n}", flush=True)


def cambi_storici():
    z = zipfile.ZipFile(io.BytesIO(scarica("https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist.zip")))
    righe = csv.DictReader(io.TextIOWrapper(z.open(z.namelist()[0]), "utf-8"))
    return sorted((r["Date"], float(r["USD"])) for r in righe if r["Date"] >= "2024-01-01")


def apri(dati):
    """Prezzi di un archivio giornaliero, letto in memoria: su disco sarebbero migliaia di piccoli file."""
    import py7zr
    from py7zr.io import BytesIOFactory

    f, usd, giochi = dati
    with py7zr.SevenZipFile(f) as z:
        nomi = [x for x in z.getnames() if x.endswith("/prices") and CATEGORIE.get(int(x.split("/")[1])) in giochi]
        memoria = BytesIOFactory(200_000_000)
        z.extract(targets=nomi, factory=memoria)
    prezzi = {g: {} for g in giochi}
    for nome, b in memoria.products.items():
        b.seek(0)
        leggi(json.loads(b.read())["results"], prezzi[CATEGORIE[int(nome.replace("\\", "/").split("/")[1])]])
    return int(f.stem.replace("-", "")), {g: colonna(p, usd) for g, p in prezzi.items() if p}


def importa(cartella, giochi):
    cambi = cambi_storici()
    archivi = {g: carica(g) for g in giochi}
    lavori = []
    for f in sorted(Path(cartella).glob("*.7z")):
        giorno = int(f.stem.replace("-", ""))
        servono = [g for g in giochi if giorno not in archivi[g]["giorni"]]
        if servono:
            lavori.append((f, [c for d, c in cambi if d <= f.stem][-1], servono))
    colonne = {g: {} for g in giochi}
    with Pool(max(1, (os.cpu_count() or 2) // 2)) as p:
        for giorno, trovati in p.imap(apri, lavori):
            for g, c in trovati.items():
                colonne[g][giorno] = c
            print(giorno, sum(len(k) for k, _ in trovati.values()), flush=True)
    for g, c in colonne.items():
        if c:
            a = sfoltisci(unisci(archivi[g], c))
            salva(g, a)
            print(g, len(a["ids"]), "prodotti,", len(a["giorni"]), "giorni")


if __name__ == "__main__":
    if sys.argv[1:2] == ["importa"]:
        importa(sys.argv[2], sys.argv[3:] or [g for g in ATTIVI if GIOCHI[g]["tcg"]])
