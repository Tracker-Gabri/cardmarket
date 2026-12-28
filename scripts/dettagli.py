"""Rarità, versione, numero, prodotto TCGplayer e foto esatti di ogni carta, da CardTrader (serve CARDTRADER_TOKEN).

CardTrader collega ogni sua scheda all'id Cardmarket, quindi distingue anche le versioni che nel listino
Cardmarket hanno lo stesso nome (V.1, V.2...). Risultato: un file per gioco in dati/catalogo/cardtrader/
Uso: python scripts/dettagli.py [prova]
"""
import json
import os
import sys
import time
from collections import Counter, defaultdict

from comune import CATALOGO, GIOCHI, scarica_json, scrivi

API = "https://api.cardtrader.com/api/v2"
GIOCHI_CT = {g["ct"]: slug for slug, g in GIOCHI.items() if g.get("ct")}


def rarita(b):
    for campo in ("fixed_properties", "properties_hash"):
        for k, v in (b.get(campo) or {}).items():
            if "rarity" in k and v:
                return str(v)
    return ""


def numero(b):
    for campo in ("fixed_properties", "properties_hash"):
        v = (b.get(campo) or {}).get("collector_number")
        if v:
            return str(v)
    return ""


def giochi_disponibili(h):
    """Per ogni gioco di CardTrader: numero di set e, da un set recente, collegamenti Cardmarket, rarità e lingue."""
    nomi = scarica_json(f"{API}/games", headers=h)
    nomi = {g["id"]: g.get("display_name") or g["name"] for g in (nomi["array"] if isinstance(nomi, dict) else nomi)}
    esp = defaultdict(list)
    for e in scarica_json(f"{API}/expansions", headers=h):
        esp[e["game_id"]].append(e)
    for g, lista in sorted(esp.items()):
        for e in sorted(lista, key=lambda e: -e["id"])[len(lista) // 3:][:1]:
            try:
                b = scarica_json(f"{API}/blueprints/export?expansion_id={e['id']}", headers=h)
                offerte = scarica_json(f"{API}/marketplace/products?expansion_id={e['id']}", headers=h)
            except RuntimeError as err:
                print(g, nomi.get(g), err)
                continue
            proprieta = Counter(k for x in b for k in x.get("fixed_properties") or {})
            lingue = Counter(str(v) for l in offerte.values() for o in l
                             for k, v in (o.get("properties_hash") or {}).items() if k.endswith("language"))
            print("##", g, nomi.get(g), len(lista), "set |", e["name"], len(b), "schede, con id Cardmarket",
                  sum(bool(x.get("card_market_ids")) for x in b), "TCGplayer", sum(bool(x.get("tcg_player_id")) for x in b),
                  "Scryfall", sum(bool(x.get("scryfall_id")) for x in b), "|", dict(proprieta), "|", dict(lingue.most_common(14)))
            time.sleep(1.1)


def main(prova):
    h = {"Authorization": f"Bearer {os.environ['CARDTRADER_TOKEN']}"}
    esp = [e for e in scarica_json(f"{API}/expansions", headers=h) if e["game_id"] in GIOCHI_CT]
    if prova:
        giochi_disponibili(h)
        return
    tabelle = {g: {"rar": {"": 0}, "ver": {"": 0}, "carte": {}} for g in GIOCHI_CT.values()}
    errori, conta = Counter(), Counter()
    for n, e in enumerate(esp, 1):
        gioco = GIOCHI_CT[e["game_id"]]
        t = tabelle[gioco]
        try:
            schede = scarica_json(f"{API}/blueprints/export?expansion_id={e['id']}", headers=h)
        except RuntimeError as err:
            errori[gioco] += 1
            print("  ", err, flush=True)
            continue
        for b in schede:
            cm = b.get("card_market_ids") or []
            conta[gioco, "con id" if cm else "senza id"] += 1
            for i in cm:
                # Due schede per lo stesso id non dovrebbero esistere: si tiene la prima
                t["carte"].setdefault(str(i), [
                    b["id"], numero(b), t["rar"].setdefault(rarita(b), len(t["rar"])),
                    t["ver"].setdefault(b.get("version") or "", len(t["ver"])), b.get("tcg_player_id") or 0])
        if n % 200 == 0:
            print(f"{n}/{len(esp)}", flush=True)
        time.sleep(0.12)
    for gioco, t in tabelle.items():
        f = CATALOGO / "cardtrader" / f"{gioco}.json"
        prima = len(json.loads(f.read_text(encoding="utf-8"))["carte"]) if f.exists() else 0
        print(gioco, len(t["carte"]), "id Cardmarket,", errori[gioco], "errori,", conta[gioco, "senza id"], "schede senza id")
        # Una lettura incompleta non deve cancellare i dettagli già raccolti
        if len(t["carte"]) < 0.95 * prima or not t["carte"]:
            print(f"::warning::{gioco}: lettura incompleta, tengo i dettagli precedenti")
            continue
        scrivi(f, {"rar": list(t["rar"]), "ver": list(t["ver"]), "carte": t["carte"]})


if __name__ == "__main__":
    main(sys.argv[1:2] == ["prova"])
