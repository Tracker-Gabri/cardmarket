"""Storico giornaliero dei prezzi, per il grafico nella scheda della carta.

Archivio (ramo "storico" del repository, cartella dati/storico): per ogni gioco un file .npz con
  ids     id Cardmarket delle carte
  giorni  date come numero AAAAMMGG
  t l v   Cardmarket: tendenza, offerta più bassa, prezzo medio delle vendite dell'ultimo giorno
  c e     CardTrader, eBay
          tutti in centesimi [carta, giorno], 0 = nessun prezzo
Si tiene un valore al giorno per gli ultimi 90 giorni, poi uno a settimana.

I prezzi TCGplayer hanno un archivio a parte (tcgplayer.py), perché seguono i prodotti TCGplayer.

Per la pagina: site/dati/storico/<gioco>/<n>.json, un file ogni BLOCCO carte nell'ordine del listino.
"""
from datetime import date

import numpy as np

from comune import RADICE, SITO, scrivi

ARCHIVIO = RADICE / "dati" / "storico"
SERIE = "tlvce"
BLOCCO = 200


def cent(v):
    return min(int(round((v or 0) * 100)), 2_000_000_000)


def carica(slug):
    p = ARCHIVIO / f"{slug}.npz"
    if not p.exists():
        return {"ids": np.zeros(0, np.int64), "giorni": np.zeros(0, np.int64),
                **{s: np.zeros((0, 0), np.int32) for s in SERIE}}
    with np.load(p) as f:
        a = {k: f[k] for k in f.files}
    for s in SERIE:  # serie aggiunta dopo la creazione dell'archivio
        a.setdefault(s, np.zeros((len(a["ids"]), len(a["giorni"])), np.int32))
    return a


def aggiungi(a, giorno, ids, valori):
    """Inserisce (o sostituisce) la colonna di un giorno. valori: {serie: centesimi nell'ordine di ids}."""
    ids = np.asarray(ids, np.int64)
    tutti = np.union1d(a["ids"], ids)
    giorni = np.union1d(a["giorni"], [giorno]).astype(np.int64)
    righe, colonne = np.searchsorted(tutti, a["ids"]), np.searchsorted(giorni, a["giorni"])
    mie, mia = np.searchsorted(tutti, ids), int(np.searchsorted(giorni, giorno))
    out = {"ids": tutti, "giorni": giorni}
    for s in SERIE:
        m = np.zeros((len(tutti), len(giorni)), np.int32)
        if a[s].size:
            m[np.ix_(righe, colonne)] = a[s]
        if s in valori:
            m[mie, mia] = valori[s]
        out[s] = m
    return out


def data(g):
    return date(g // 10000, g // 100 % 100, g % 100)


def giorni_da_tenere(giorni):
    """Indici: tutti gli ultimi 90 giorni, poi il primo di ogni settimana."""
    date_ = [data(int(g)) for g in giorni]
    tieni, viste = [], set()
    for i, d in enumerate(date_):
        settimana = d.isocalendar()[:2]
        if (date_[-1] - d).days <= 90 or settimana not in viste:
            tieni.append(i)
        viste.add(settimana)
    return tieni


def sfoltisci(a):
    tieni = giorni_da_tenere(a["giorni"])
    return {**a, "giorni": a["giorni"][tieni], **{s: a[s][:, tieni] for s in SERIE}}


def salva(slug, a):
    ARCHIVIO.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(ARCHIVIO / f"{slug}.npz", **a)


def compatta(riga):
    """Centesimi separati da virgola; vuoto = come il precedente. Serie senza prezzi: stringa vuota.
    "12;5,6" = i primi 12 giorni non hanno prezzo."""
    primo = next((i for i, v in enumerate(riga) if v), None)
    if primo is None:
        return ""
    out, prima = [], None
    for v in riga[primo:]:
        out.append("" if v == prima else str(v))
        prima = v
    return (f"{primo};" if primo else "") + ",".join(out)


def pubblica(slug, a, ids, medie, tcg, prodotti, lingue):
    """Scrive i blocchi per la pagina. medie: [media 7 giorni, media 1 giorno] per carta;
    prodotti: id TCGplayer di ogni carta, 0 se non collegata; lingue: {id: {lingua: prezzo CardTrader}}."""
    cartella = SITO / "storico" / slug
    if cartella.exists():
        for f in cartella.glob("*.json"):
            f.unlink()
    posto = np.searchsorted(a["ids"], ids)
    giorni = a["giorni"].tolist()
    riga_tcg = {p: i for i, p in enumerate(tcg["ids"].tolist())}
    for inizio in range(0, len(ids), BLOCCO):
        r = posto[inizio:inizio + BLOCCO]
        serie = {s: [compatta(x) for x in a[s][r].tolist()] for s in SERIE}
        serie["u"] = [compatta(tcg["u"][riga_tcg[p]].tolist()) if p in riga_tcg else "" for p in prodotti[inizio:inizio + BLOCCO]]
        scrivi(cartella / f"{inizio // BLOCCO}.json",
               {"li": {k: v for k, i in enumerate(ids[inizio:inizio + BLOCCO]) if (v := lingue.get(str(i)))}, "g": giorni, "gu": tcg["giorni"].tolist(), "m": medie[inizio:inizio + BLOCCO], **{s: v for s, v in serie.items() if any(v)}})
