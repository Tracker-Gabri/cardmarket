"""Rarità, versione, numero, prodotto TCGplayer e foto esatti di ogni carta, da CardTrader (serve CARDTRADER_TOKEN).

CardTrader collega ogni sua scheda all'id Cardmarket, quindi distingue anche le versioni che nel listino
Cardmarket hanno lo stesso nome (V.1, V.2...). Risultato: dati/catalogo/cardtrader.json
Uso: python scripts/dettagli.py [prova]
"""
import json
import os
import sys
import time
from collections import Counter, defaultdict

from comune import CATALOGO, scarica_json, scrivi

API = "https://api.cardtrader.com/api/v2"
GIOCHI_CT = {5: "pokemon", 4: "yugioh", 9: "dragonball", 15: "onepiece"}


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
    tabelle = {"rar": {"": 0}, "ver": {"": 0}}
    carte, errori, conta = defaultdict(list), 0, Counter()
    for n, e in enumerate(esp, 1):
        try:
            schede = scarica_json(f"{API}/blueprints/export?expansion_id={e['id']}", headers=h)
        except RuntimeError as err:
            errori += 1
            print("  ", err, flush=True)
            if errori > 40:
                raise
            continue
        for b in schede:
            cm = b.get("card_market_ids") or []
            conta[GIOCHI_CT[e["game_id"]], "con id" if cm else "senza id"] += 1
            for i in cm:
                carte[str(i)].append([
                    b["id"], numero(b),
                    tabelle["rar"].setdefault(rarita(b), len(tabelle["rar"])),
                    tabelle["ver"].setdefault(b.get("version") or "", len(tabelle["ver"])),
                    b.get("tcg_player_id") or 0,
                    # Con l'id TCGplayer la foto esatta c'è già: si salva solo il nome delle altre
                    "" if b.get("tcg_player_id") else (b.get("image_url") or "").rsplit("/preview_", 1)[-1]])
        if n % 200 == 0:
            print(f"{n}/{len(esp)}", flush=True)
        time.sleep(0.12)
    if len(carte) < 50000:
        raise SystemExit(f"Solo {len(carte)} carte: tengo i dettagli precedenti")
    scrivi(CATALOGO / "cardtrader.json", {"rar": list(tabelle["rar"]), "ver": list(tabelle["ver"]), "carte": carte})
    print(len(carte), "id Cardmarket,", errori, "errori,", dict(conta))
    print("con più schede:", sum(1 for v in carte.values() if len(v) > 1))


if __name__ == "__main__":
    main(sys.argv[1:2] == ["prova"])
