"""Scarica i prezzi del giorno e genera i file letti dalla pagina (site/dati/*.json).

Cardmarket: listino pubblico, sempre. CardTrader ed eBay: solo se ci sono le credenziali
nelle variabili CARDTRADER_TOKEN e EBAY_CLIENT_ID / EBAY_CLIENT_SECRET.
"""
import base64
import json
import os
import re
import sys
import time
import urllib.parse
from collections import Counter, defaultdict
from datetime import datetime, timezone
from statistics import median

import storico
import tcgplayer
from comune import ATTIVI, CATALOGO, GIOCHI, SITO, cardmarket, codice, pulisci, scarica, scarica_json, scrivi

STATO = CATALOGO.parent / "stato"  # prezzi CardTrader/eBay già raccolti, riusati tra un giro e l'altro
MINUTI_CARDTRADER = float(os.environ.get("MINUTI_CARDTRADER") or 150)
EBAY_CHIAMATE = int(os.environ.get("EBAY_CHIAMATE") or 4500)


def oggi():
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def carica(p, vuoto):
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else vuoto


def cambi():
    x = scarica("https://www.ecb.europa.eu/stats/eurofxref/eurofxref-daily.xml").decode()
    v = dict(re.findall(r"currency='([A-Z]{3})' rate='([\d.]+)'", x))
    return {"data": re.search(r"time='([\d-]+)'", x)[1], "JPY": float(v["JPY"]), "USD": float(v["USD"])}


# ------------------------------------------------------------ CardTrader

ASIA = {"jp", "kr", "zh-CN", "zh-TW", "th", "id"}


def lingue_giapponesi():
    """Id Cardmarket delle carte in edizione giapponese."""
    out = set()
    for slug, conf in ATTIVI.items():
        esp = json.loads((CATALOGO / f"{slug}.json").read_text(encoding="utf-8"))["esp"]
        out |= {p["idProduct"] for p in cardmarket("prodotti", conf["cm"])[0]
                if (esp.get(str(p["idExpansion"])) or ["", "", ""])[2] == "JP"}
    return out


def lingua(offerta):
    return next((str(v) for k, v in (offerta.get("properties_hash") or {}).items() if k.endswith("_language") and v), "")


def cardtrader(token, cambio):
    """Prezzo minimo CardTrader per idProduct Cardmarket, un'espansione al secondo.

    Una scheda CardTrader può riunire l'edizione inglese e quella giapponese, che su Cardmarket sono due prodotti:
    in quel caso a ciascuna vanno solo le offerte nella sua lingua.
    """
    jp = lingue_giapponesi()
    api = "https://api.cardtrader.com/api/v2"
    h = {"Authorization": f"Bearer {token}"}
    p = STATO / "cardtrader.json"
    stato = carica(p, {"esp": {}, "prezzi": {}})
    ids = {g["ct"] for g in ATTIVI.values() if g.get("ct")}
    stato.setdefault("nomi", {})
    stato.setdefault("lingue", {})
    stato.setdefault("set", {})
    esp = [e for e in scarica_json(f"{api}/expansions", headers=h) if e["game_id"] in ids]
    esp.sort(key=lambda e: stato["esp"].get(str(e["id"]), ""))  # prima le meno aggiornate
    fine = time.time() + MINUTI_CARDTRADER * 60
    fatte = errori = 0
    for e in esp:
        if time.time() > fine:
            break
        try:
            schede = scarica_json(f"{api}/blueprints/export?expansion_id={e['id']}", headers=h)
            offerte = scarica_json(f"{api}/marketplace/products?expansion_id={e['id']}", headers=h)
        except RuntimeError as err:
            errori += 1
            print("  CardTrader:", err)
            if errori > 20:
                break
            continue
        for b in schede:
            cm = b.get("card_market_ids") or b.get("card_market_id") or []
            cm = cm if isinstance(cm, list) else [cm]
            valori = []
            for o in offerte.get(str(b["id"]), []):
                pr = o.get("price") or {"cents": o.get("price_cents"), "currency": o.get("price_currency")}
                if pr.get("cents") and not o.get("on_vacation"):
                    tasso = {"EUR": 1, "USD": cambio["USD"]}.get(pr["currency"])
                    if tasso:
                        valori.append((pr["cents"] / 100 / tasso, lingua(o)))
            # Si separano le lingue solo se sappiamo distinguere le due edizioni
            miste = len(cm) > 1 and 0 < sum(i in jp for i in cm) < len(cm)
            # Flesh and Blood: su Cardmarket normale e foil sono prodotti diversi e CardTrader li unisce senza dire quale è quale
            unite = len(cm) > 1 and e["game_id"] == GIOCHI["fab"]["ct"]
            for i in cm:
                stato["set"][str(i)] = e["id"]
                if unite:
                    stato["prezzi"].pop(str(i), None)
                    continue
                miei = [(v, l) for v, l in valori if not miste or (l == "jp" if i in jp else l not in ASIA)]
                minimi = {}
                for v, l in miei:
                    if l:
                        minimi[l] = min(round(v, 2), minimi.get(l, 1e9))
                if minimi:
                    stato["lingue"][str(i)] = minimi
                else:
                    stato["lingue"].pop(str(i), None)
                if miei:
                    stato["prezzi"][str(i)] = [round(min(miei)[0], 2), b["id"]]
                else:
                    stato["prezzi"].pop(str(i), None)
        stato["esp"][str(e["id"])] = datetime.now(timezone.utc).isoformat(timespec="minutes")
        stato["nomi"][str(e["id"])] = [e["name"], (e.get("code") or "").upper()]
        fatte += 1
        if fatte % 50 == 0:
            print(f"  CardTrader: {fatte}/{len(esp)} espansioni", flush=True)
        time.sleep(1.05)
    scrivi(p, stato)
    print(f"CardTrader: {fatte}/{len(esp)} espansioni, {len(stato['prezzi'])} prezzi")


# ------------------------------------------------------------ eBay

SCARTA = re.compile(r"proxy|orica|custom|replica|fake|fan ?art|lotto|\blot\b|bundle|digital|\bpsa\b|\bbgs\b|\bcgc\b|gradat|graded|metal|metallo|sleeve|playmat", re.I)


def ebay(cid, segreto, candidati):
    """Mediana degli annunci Compralo Subito su ebay.it, per le carte di maggior valore."""
    aut = base64.b64encode(f"{cid}:{segreto}".encode()).decode()
    tok = scarica_json("https://api.ebay.com/identity/v1/oauth2/token",
                       headers={"Authorization": f"Basic {aut}", "Content-Type": "application/x-www-form-urlencoded"},
                       dati=b"grant_type=client_credentials&scope=https%3A%2F%2Fapi.ebay.com%2Foauth%2Fapi_scope")["access_token"]
    h = {"Authorization": f"Bearer {tok}", "X-EBAY-C-MARKETPLACE-ID": "EBAY_IT"}
    p = STATO / "ebay.json"
    stato = carica(p, {})
    # Prima le carte mai cercate (in ordine di valore), poi quelle controllate da più tempo
    candidati.sort(key=lambda c: (stato.get(str(c[0]), [0, 0, ""])[2], -c[2]))
    errori = 0
    for i, testo, _ in candidati[:EBAY_CHIAMATE]:
        q = urllib.parse.urlencode({"q": testo[:100], "limit": 50, "filter": "buyingOptions:{FIXED_PRICE},priceCurrency:EUR"})
        try:
            r = scarica_json(f"https://api.ebay.com/buy/browse/v1/item_summary/search?{q}", tentativi=2, headers=h)
        except RuntimeError as e:
            errori += 1
            if errori > 10:
                print("  eBay interrotto:", e)
                break
            continue
        v = [float(a["price"]["value"]) for a in r.get("itemSummaries", [])
             if a.get("price", {}).get("currency") == "EUR" and not SCARTA.search(a.get("title", ""))]
        stato[str(i)] = [round(median(v), 2) if v else 0, len(v), oggi()]
    scrivi(p, stato)
    print(f"eBay: {sum(1 for v in stato.values() if v[0])} carte con prezzo")


# ------------------------------------------------------------ file per la pagina

def prezzi_cm(l):
    """(minimo, tendenza, medie 30/7/1 giorni). Le carte solo foil/reverse usano quel prezzo."""
    s = "" if l.get("trend") or l.get("low") else ("-holo" if "low-holo" in l else "-foil")
    return [l.get(k + s) or 0 for k in ("low", "trend", "avg30", "avg7", "avg1")]


def prezzi_foil(l):
    """(minimo, tendenza) della versione foil o reverse, se la carta esiste anche normale."""
    if not (l.get("trend") or l.get("low")):
        return 0, 0
    s = "-holo" if "low-holo" in l else "-foil"
    return l.get("low" + s) or 0, l.get("trend" + s) or 0


def gioco(slug, stato_ct, eb, candidati):
    conf = GIOCHI[slug]
    ct, lingue = stato_ct["prezzi"], stato_ct.get("lingue", {})
    cat = json.loads((CATALOGO / f"{slug}.json").read_text(encoding="utf-8"))
    prodotti, _ = cardmarket("prodotti", conf["cm"])
    listino, creato = cardmarket("prezzi", conf["cm"])
    listino = {x["idProduct"]: x for x in listino}
    if len(prodotti) < 500 or len(listino) < 500:
        raise RuntimeError(f"{slug}: listino Cardmarket incompleto, mantengo il precedente")

    gemelle = defaultdict(list)
    for p in prodotti:
        gemelle[(p["idExpansion"], p["name"])].append(p["idProduct"])
    versione = {i: n for ids in gemelle.values() if len(ids) > 1 for n, i in enumerate(sorted(ids), 1)}
    quante = {i: len(ids) for ids in gemelle.values() for i in ids}

    # Le espansioni senza nome prendono quello di CardTrader, se la maggioranza delle carte concorda
    voti = defaultdict(Counter)
    for p in prodotti:
        voti[p["idExpansion"]][stato_ct.get("set", {}).get(str(p["idProduct"]))] += 1
    for e, v in voti.items():
        info = cat["esp"].get(str(e))
        s, n = v.most_common(1)[0]
        if info and not info[0] and s and n > sum(v.values()) / 2:
            info[0], info[1] = stato_ct["nomi"][str(s)][0], info[1] or stato_ct["nomi"][str(s)][1]

    nomi, ja, esp, rar, ver = {}, [], {}, {"": 0}, {"": 0}
    col = {k: [] for k in ("id", "n", "e", "num", "r", "ver", "q", "v", "img", "low", "tr", "a30", "lf", "tf", "ct", "ctb", "eb")}
    prodotti.sort(key=lambda p: p["idProduct"])
    medie, usa = [], []
    for p in prodotti:
        i = p["idProduct"]
        c = cat["carte"].get(str(i)) or ["", "", 0, "", 0, "", 5]  # carta più nuova del catalogo
        nome = pulisci(p["name"])
        if nome not in nomi:
            nomi[nome] = len(nomi)
            ja.append(c[3])
        elif c[3] and not ja[nomi[nome]]:
            ja[nomi[nome]] = c[3]
        e = p["idExpansion"]
        if e not in esp:
            esp[e] = [len(esp), [e] + (cat["esp"].get(str(e)) or ["", "", "", p["dateAdded"][:10]])]
        low, tr, a30, a7, a1 = prezzi_cm(listino.get(i, {}))
        usa.append(c[4])
        medie.append([storico.cent(a7), storico.cent(a1)])
        ctp = ct.get(str(i)) or [0, 0]
        num = codice(p["name"]) or c[0]
        lf, tf = prezzi_foil(listino.get(i, {}))
        riga = {"id": i, "n": nomi[nome], "e": esp[e][0], "num": num, "r": rar.setdefault(c[1], len(rar)),
                "ver": ver.setdefault(c[5], len(ver)), "q": c[6],
                "v": versione.get(i, 0) if not c[6] & 16 else quante[i] + 1 - versione[i], "img": c[2], "low": low, "tr": tr, "a30": a30, "lf": lf, "tf": tf,
                "ct": ctp[0], "ctb": ctp[1], "eb": (eb.get(str(i)) or [0])[0]}
        for k, v in riga.items():
            col[k].append(v)
        # eBay non distingue le versioni (V.1, V.2) della stessa carta: si cercano solo quelle univoche
        if riga["tr"] >= 5 and not riga["v"]:
            candidati.append((i, " ".join(x for x in (re.sub(r"\s*\[.*?\]|//.*", "", nome), num) if x), riga["tr"]))
    archivio = storico.aggiungi(storico.carica(slug), int(creato[:10].replace("-", "")), col["id"], {
        "v": [m[1] for m in medie], **{s: [storico.cent(v) for v in col[k]] for s, k in zip("tlce", ("tr", "low", "ct", "eb"))}})
    archivio = storico.sfoltisci(archivio)
    storico.salva(slug, archivio)
    storico.pubblica(slug, archivio, col["id"], medie, tcgplayer.carica(slug), usa, lingue)
    # Prezzi per lingua, letti dalla pagina solo quando si sceglie una lingua: {lingua: [posizioni come differenze, prezzi]}
    per_lingua = defaultdict(lambda: [[], []])
    for n, i in enumerate(col["id"]):
        for l, v in lingue.get(str(i), {}).items():
            per_lingua[l][0].append(n)
            per_lingua[l][1].append(v)
    scrivi(SITO / "lingue" / f"{slug}.json", {l: [[b - a for a, b in zip([0] + n, n)], v] for l, (n, v) in per_lingua.items()})
    for k in ("lf", "tf", "ct", "ctb", "eb"):
        if not any(col[k]):
            col[k] = []
    # Id come differenze: il file si comprime molto meglio
    col["id"] = [b - a for a, b in zip([0] + col["id"], col["id"])]
    scrivi(SITO / f"{slug}.json", {"nomi": list(nomi), "ja": ja, "esp": [x[1] for x in esp.values()], "rar": list(rar), "vers": list(ver), **col})
    prezzate = sum(1 for a, b in zip(col["low"], col["tr"]) if a or b)
    print(f"{slug}: {len(prodotti)} carte, {prezzate} con prezzo Cardmarket")
    return {"nome": conf["nome"], "lingue": {l: len(n) for l, (n, _) in per_lingua.items()}, "carte": len(prodotti), "prezzate": prezzate, "aggiornato": creato,
            "ct": sum(1 for x in col["ct"] if x), "eb": sum(1 for x in col["eb"] if x)}


def tutti():
    ct = carica(STATO / "cardtrader.json", {"prezzi": {}})
    eb = carica(STATO / "ebay.json", {})
    candidati = []
    return {s: gioco(s, ct, eb, candidati) for s in ATTIVI}, candidati


def main():
    cambio = cambi()
    # Quando cambia solo la pagina si riusano i prezzi CardTrader ed eBay già raccolti
    interroga = os.environ.get("SOLO_PAGINA") != "true"
    token = interroga and os.environ.get("CARDTRADER_TOKEN")
    chiavi = interroga and os.environ.get("EBAY_CLIENT_ID"), os.environ.get("EBAY_CLIENT_SECRET")
    # Un problema con CardTrader o eBay non deve fermare i prezzi Cardmarket
    if token:
        try:
            cardtrader(token, cambio)
        except Exception as e:
            print(f"::warning::CardTrader non aggiornato: {e}")
    if interroga:
        try:
            tcgplayer.aggiorna(cambio["USD"])
        except Exception as e:
            print(f"::warning::TCGplayer non aggiornato: {e}")
    info, candidati = tutti()
    if all(chiavi):
        try:
            ebay(*chiavi, candidati)
            info, _ = tutti()
        except Exception as e:
            print(f"::warning::eBay non aggiornato: {e}")
    scrivi(SITO / "info.json", {"giochi": info, "cambio": cambio, "blocco": storico.BLOCCO, "generato": datetime.now(timezone.utc).isoformat(timespec="minutes")})


if __name__ == "__main__":
    sys.exit(main())
