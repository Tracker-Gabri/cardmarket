"""Rarità, versione, numero, prodotto TCGplayer e foto esatti di ogni carta, da CardTrader (serve CARDTRADER_TOKEN).

CardTrader collega ogni sua scheda all'id Cardmarket, quindi distingue anche le versioni che nel listino
Cardmarket hanno lo stesso nome (V.1, V.2...). Risultato: dati/catalogo/cardtrader.json
Uso: python scripts/dettagli.py [prova]
"""
import json
import os
import re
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


def main(prova):
    h = {"Authorization": f"Bearer {os.environ['CARDTRADER_TOKEN']}"}
    esp = [e for e in scarica_json(f"{API}/expansions", headers=h) if e["game_id"] in GIOCHI_CT]
    if prova:
        # Un set per gioco con le lingue delle offerte, e le serie giapponesi di Yu-Gi-Oh! presenti
        dl = [e for e in esp if e["game_id"] == 4 and re.search(r"duelist legacy|^dl\d", f"{e['name']} {e['code']}", re.I)]
        print("Duelist Legacy:", dl)
        scelte = dl[:2] + [e for e in esp if e.get("code", "").lower() in ("op01", "op05", "fb01", "bt1", "sv1s")]
        for e in scelte:
            b = scarica_json(f"{API}/blueprints/export?expansion_id={e['id']}", headers=h)
            offerte = scarica_json(f"{API}/marketplace/products?expansion_id={e['id']}", headers=h)
            print("##", GIOCHI_CT[e["game_id"]], e, len(b), "schede")
            x = {k: v for k, v in (b[0] if b else {}).items()}
            print(json.dumps(x, ensure_ascii=False)[:1500])
            lingue = Counter()
            for x in b:
                for o in offerte.get(str(x["id"]), []):
                    pr = o.get("properties_hash") or {}
                    lingue.update((k, str(v), "più id" if len(x.get("card_market_ids") or []) > 1 else "un id") for k, v in pr.items() if "language" in k)
            print(lingue.most_common(20))
            print("esempio offerta:", json.dumps({k: v for k, v in next((o[0] for o in offerte.values() if o), {}).items() if k != "user"}, ensure_ascii=False)[:900])
            time.sleep(1.1)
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
