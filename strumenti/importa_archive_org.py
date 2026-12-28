"""Aggiunge all'archivio i vecchi listini Cardmarket scaricati con scarica_archive_org.py.

Uso: python strumenti/importa_archive_org.py CARTELLA_PROGETTO CARTELLA_FILE
I giorni già presenti si completano soltanto: si riempiono le serie che mancano, senza toccare le altre.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1]) / "scripts"))
import prezzi
import storico

for slug, g in (("pokemon", 6), ("yugioh", 3)):
    a = storico.carica(slug)
    validi, nuovi, completati = set(a["ids"].tolist()), 0, 0
    for f in sorted(Path(sys.argv[2]).glob(f"{g}_*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        giorno = int(d["createdAt"][:10].replace("-", ""))
        righe = [x for x in d["priceGuides"] if x["idProduct"] in validi]
        v = [prezzi.prezzi_cm(x) for x in righe]
        valori = {s: [storico.cent(x[n]) for x in v] for s, n in (("l", 0), ("t", 1), ("v", 4))}
        giorni = a["giorni"].tolist()
        if giorno in giorni:
            valori = {s: x for s, x in valori.items() if not a[s][:, giorni.index(giorno)].any()}
            completati += bool(valori)
        else:
            nuovi += 1
        if valori:
            a = storico.aggiungi(a, giorno, [x["idProduct"] for x in righe], valori)
    a = storico.sfoltisci(a)
    storico.salva(slug, a)
    print(slug, nuovi, "giorni aggiunti,", completati, "completati,", len(a["giorni"]), "in tutto")
