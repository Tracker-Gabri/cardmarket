"""Costruisce dati/catalogo/*.json: nomi delle espansioni, numeri, rarità, immagini e nomi giapponesi.

I file pubblici di Cardmarket contengono solo id e nome della carta. Il resto si ricava
confrontando ogni espansione con TCGdex (Pokémon), TCGCSV (tutti) e YAML Yugi (Yu-Gi-Oh!).
Uso: python scripts/catalogo.py [--cache CARTELLA] [gioco ...]
"""
import argparse
import csv
import io
import json
import re
import subprocess
import time
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

import tcgplayer
from comune import CATALOGO, GIOCHI, cardmarket, codice, norm, scarica, scrivi

SOGLIA = 0.5  # somiglianza minima (Jaccard) per dare un nome a un'espansione


def in_cache(cache, nome, url):
    p = cache / nome
    if not p.exists():
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(scarica(url))
        time.sleep(0.2)  # tcgcsv chiede almeno 0,1 s tra le richieste
    return json.loads(p.read_text(encoding="utf-8")) if nome.endswith(".json") else p.read_text(encoding="utf-8")


def gruppi_tcg(cache, categoria):
    """Set TCGplayer: nome, data, lingua e carte indicizzate per chiave."""
    out = []
    for g in in_cache(cache, f"tcg/g_{categoria}.json", f"https://tcgcsv.com/tcgplayer/{categoria}/groups")["results"]:
        gid = g["groupId"]
        try:
            prodotti = in_cache(cache, f"tcg/{categoria}_{gid}.json",
                                f"https://tcgcsv.com/tcgplayer/{categoria}/{gid}/products")["results"]
        except RuntimeError as e:
            print("  salto", e)
            continue
        carte = defaultdict(list)
        for p in prodotti:
            ext = {x["name"]: x["value"] for x in p["extendedData"]}
            if "Number" not in ext and "Rarity" not in ext:
                continue  # buste, box e accessori
            num = ext.get("Number", "")
            r = {"id": p["productId"], "num": num, "rar": ext.get("Rarity", "")}
            for k in {norm(p["name"]), "#" + num}:
                carte[k].append(r)
        if carte:
            nome = re.sub(r"^[A-Za-z0-9.-]{1,10}:\s+", "", g["name"])
            out.append({"id": gid, "nome": nome, "sigla": g.get("abbreviation") or "", "data": g["publishedOn"][:10],
                        "lingua": "JP" if categoria == 85 else "EN", "carte": carte})
    return out


def migliori(espansioni, gruppi, chiavi_di, date_esp):
    """Per ogni espansione: (punteggio, gruppo) più simile per insieme di carte."""
    indice = defaultdict(set)
    chiavi = []
    for i, g in enumerate(gruppi):
        ks = chiavi_di(g)
        chiavi.append(ks)
        for k in ks:
            indice[k].add(i)
    out = {}
    for e, ks in espansioni.items():
        comuni = Counter(i for k in ks for i in indice.get(k, ()))
        voti = [(n / (len(ks) + len(chiavi[i]) - n), i) for i, n in comuni.items()]
        # A parità (ristampe con le stesse carte) vince il set uscito più vicino
        voti.sort(key=lambda v: (-round(v[0], 2), giorni(date_esp[e], gruppi[v[1]]["data"])))
        out[e] = [(s, gruppi[i]) for s, i in voti[:4] if s >= SOGLIA]
    return out


def giorni(a, b):
    try:
        return abs((date.fromisoformat(a) - date.fromisoformat(b)).days)
    except ValueError:
        return 99999


# ---------------------------------------------------------------- Pokémon

def leggi_tcgdex(cache):
    base = cache / "tcgdex"
    if not base.exists():
        subprocess.run(["git", "clone", "-q", "--depth", "1",
                        "https://github.com/tcgdex/cards-database.git", str(base)], check=True)
    esp, carte = {}, {}
    for radice, lingua, chiave in (("data", "EN", "en"), ("data-asia", "JP", "ja")):
        for f in sorted((base / radice).glob("*/*.ts")):
            t = f.read_text(encoding="utf-8")
            blocco = re.search(r"\bname:\s*\{(.*?)\n\s*\}", t, re.S)
            nomi = dict(re.findall(r"""['"]?([a-z-]+)['"]?:\s*["'`](.+?)["'`],?\s*$""", blocco[1] if blocco else "", re.M))
            nome = nomi.get(chiave) or f.stem
            sigla = re.search(r"\bid:\s*[\"'](.+?)[\"']", t)
            sigla = sigla[1] if sigla else f.stem
            m = re.search(r"cardmarket:\s*(\d+)", t)
            if m:
                d = re.search(r"\d{4}-\d\d-\d\d", t)
                uff = re.search(r"official:\s*[\"'](.+?)[\"']", t)
                esp.setdefault(int(m[1]), [nome, uff[1] if uff else sigla, lingua, d[0] if d else ""])
            for c in f.with_suffix("").glob("*.ts"):
                t = c.read_text(encoding="utf-8")
                ja = re.search(r"name:\s*\{[^}]*?\bja:\s*[\"'`](.+?)[\"'`],?\s*\n", t)
                rar = re.search(r"\n\s*rarity:\s*[\"'](.+?)[\"']", t)
                for b in re.findall(r"thirdParty:\s*\{([^}]*)\}", t):
                    cm = re.search(r"cardmarket:\s*(\d+)", b)
                    if cm:
                        tp = re.search(r"tcgplayer:\s*(\d+)", b)
                        r = rar[1] if rar and rar[1] != "None" else ""
                        carte.setdefault(int(cm[1]), [c.stem, r, int(tp[1]) if tp else 0, ja[1] if ja else ""])
    return esp, carte


def giapponese_pokemon(cache):
    righe = csv.reader(io.StringIO(in_cache(
        cache, "specie.csv",
        "https://raw.githubusercontent.com/PokeAPI/pokeapi/master/data/v2/csv/pokemon_species_names.csv")))
    en, ja = {}, {}
    for r in righe:
        if r[1] == "9":
            en[r[0]] = r[2]
        elif r[1] in ("1", "11"):
            ja[r[0]] = r[2]
    return sorted(((n, ja[i]) for i, n in en.items() if i in ja), key=lambda x: -len(x[0]))


# ---------------------------------------------------------------- Yu-Gi-Oh!

def leggi_yugi(cache):
    d = in_cache(cache, "yugi.json", "https://dawnbrandbots.github.io/yaml-yugi/cards.json")
    ja, sets = {}, {}
    for c in d:
        nomi = c.get("name") or {}
        if not nomi.get("en"):
            continue
        k = norm(nomi["en"])
        if nomi.get("ja"):
            ja[k] = re.sub(r"<rt>.*?</rt>|<[^>]+>", "", nomi["ja"])
        for lingua, et in (("en", "EN"), ("ja", "JP")):
            for s in (c.get("sets") or {}).get(lingua) or []:
                g = sets.setdefault((s["set_name"], et), {
                    "id": 0, "nome": s["set_name"], "lingua": et, "data": "", "carte": defaultdict(list), "sig": Counter()})
                g["sig"][s["set_number"].split("-")[0]] += 1
                rar = s.get("rarities") or []
                g["carte"][k].append({"id": 0, "num": s["set_number"], "rar": rar[0] if len(rar) == 1 else ""})
    for g in sets.values():
        g["sigla"] = g["sig"].most_common(1)[0][0]
    return ja, list(sets.values())


# ---------------------------------------------------------------- costruzione

def collega(gioco, per_esp, esp, carte, gruppi, conf, exact):
    """{id Cardmarket: prodotto TCGplayer} solo per abbinamenti sicuri, da usare per i prezzi.

    Stessa lingua, stesso set e una sola versione. Se le versioni sono più d'una (alt art, foil...) e in
    numero uguale nei due siti si abbinano per ordine di prezzo, purché i prezzi siano confrontabili.
    """
    listino = {x["idProduct"]: x.get("trend") or 0 for x in cardmarket("prezzi", conf["cm"])[0]}
    a = tcgplayer.carica()
    usa = dict(zip(a["ids"].tolist(), a["u"][:, -1].tolist())) if len(a["giorni"]) else {}
    out = dict(exact)  # TCGdex dichiara entrambi gli id
    for e, ps in per_esp.items():
        if not gruppi[e]:
            continue
        g = gruppi[e][0][1]
        if esp[e][2] != g["lingua"]:
            continue
        stessi = defaultdict(list)
        for p in ps:
            stessi["#" + p["cod"] if p["cod"] and "#" + p["cod"] in g["carte"] else p["k"]].append(p["idProduct"])
        for k, ids in stessi.items():
            rs = [r["id"] for r in g["carte"].get(k, [])]
            if len(rs) != len(ids) or any(i in exact for i in ids):
                continue
            if len(rs) == 1:
                out[ids[0]] = rs[0]
            elif all(listino.get(i) for i in ids) and all(usa.get(r) for r in rs):
                coppie = list(zip(sorted(ids, key=lambda i: listino[i]), sorted(rs, key=lambda r: usa[r])))
                if all(0.25 <= usa[r] / 100 / listino[i] <= 4 for i, r in coppie):
                    for i, r in coppie:
                        out[i] = r
                        carte.setdefault(i, ["", "", 0, ""])[2] = r  # anche la foto giusta
    return out


def costruisci(gioco, cache):
    conf = GIOCHI[gioco]
    prodotti, _ = cardmarket("prodotti", conf["cm"])
    per_esp = defaultdict(list)
    for p in prodotti:
        p["cod"] = codice(p["name"])
        p["k"] = norm(p["name"])
        per_esp[p["idExpansion"]].append(p)
    chiavi_esp = {e: {"#" + p["cod"] if p["cod"] else p["k"] for p in ps} for e, ps in per_esp.items()}
    data_esp = {e: sorted(p["dateAdded"][:10] for p in ps)[len(ps) // 2] for e, ps in per_esp.items()}

    con_codice = gioco in ("onepiece", "dragonball")

    def chiavi_gruppo(g):
        ks = set(g["carte"])
        num = {k for k in ks if k[0:1] == "#"}
        # Le carte con codice si confrontano per codice, le altre per nome
        return num if con_codice and g.get("cat") != 27 else ks - num

    tcg = []
    for cat in conf["tcg"]:
        for g in gruppi_tcg(cache, cat):
            g["cat"] = cat
            tcg.append(g)
    immagini = migliori(chiavi_esp, tcg, chiavi_gruppo, data_esp)

    esp, carte, ja, exact = {}, {}, {}, {}
    nomi = immagini
    if gioco == "pokemon":
        esp, carte = leggi_tcgdex(cache)
        exact = {i: c[2] for i, c in carte.items() if c[2]}
        esp = {e: v for e, v in esp.items() if e in per_esp}
        for e, v in esp.items():
            if v[2] == "JP" and immagini[e] and immagini[e][0][1]["lingua"] == "JP":
                v[0] = immagini[e][0][1]["nome"]  # nome leggibile in caratteri latini
    if gioco == "yugioh":
        ja, sets = leggi_yugi(cache)
        nomi = migliori(chiavi_esp, sets, chiavi_gruppo, data_esp)

    # Nome dell'espansione
    usati = defaultdict(list)
    for e, voti in nomi.items():
        if e not in esp and voti:
            usati[(voti[0][1]["nome"], voti[0][1]["lingua"])].append((voti[0][0], e, voti[0][1]))
    presenti = {(v[0], v[2]) for v in esp.values()}
    for (nome, lingua), lista in usati.items():
        giappone = None
        if lista[0][2].get("cat") in (68, 80) and len(lista) > 1:
            # Cardmarket separa edizione inglese e giapponese con le stesse carte: l'inglese
            # è quella inserita più vicino alla data di uscita occidentale. Se le due date
            # quasi coincidono la lingua resta indeterminata ("?").
            lista.sort(key=lambda x: giorni(data_esp[x[1]], x[2]["data"]))
            giappone = max(lista[1:], key=lambda x: x[0])[1]
            if giorni(data_esp[lista[0][1]], data_esp[giappone]) < 21:
                lingua = "?"
        else:
            lista.sort(key=lambda x: -x[0])
        for i, (s, e, g) in enumerate(lista):
            et = lingua if i == 0 and (nome, lingua) not in presenti else "ALT"
            if e == giappone:
                et = "?" if lingua == "?" else "JP"
            # TCGplayer usa la data odierna quando non conosce quella vera
            inserita = data_esp[e] if data_esp[e] > "1990" else ""
            uscita = g["data"] if g["data"] < date.today().isoformat()[:8] or g["data"] > date.today().isoformat() else ""
            esp[e] = [nome, g["sigla"], et, uscita or inserita]
    for e in per_esp:
        if e not in esp:
            sig = Counter(p["cod"].split("-")[0] for p in per_esp[e] if p["cod"]).most_common(1)
            s = sig[0][0] if sig and sig[0][1] >= 0.6 * len(per_esp[e]) else ""
            d = data_esp[e] if data_esp[e] > "1990" else ""
            esp[e] = ["", s, "", d]

    # Numero, rarità e immagine di ogni carta
    def abbina(e, gruppo):
        gruppi = defaultdict(list)
        for p in per_esp[e]:
            gruppi["#" + p["cod"] if p["cod"] and "#" + p["cod"] in gruppo["carte"] else p["k"]].append(p)
        for k, ps in gruppi.items():
            rs = gruppo["carte"].get(k)
            if not rs:
                continue
            rs = sorted(rs, key=lambda r: r["id"])
            ps.sort(key=lambda p: p["idProduct"])
            for i, p in enumerate(ps):
                r = rs[i] if len(rs) == len(ps) else rs[0]
                certo = len(rs) == len(ps)
                c = carte.setdefault(p["idProduct"], ["", "", 0, ""])
                c[0] = c[0] or (r["num"] if certo or len({x["num"] for x in rs}) == 1 else "")
                c[1] = c[1] or (r["rar"] if certo or len({x["rar"] for x in rs}) == 1 else "")
                c[2] = c[2] or r["id"]

    for e in per_esp:
        for fonte in ([nomi, immagini] if nomi is not immagini else [immagini]):
            if fonte[e]:
                abbina(e, fonte[e][0][1])

    prezzi_usa = collega(gioco, per_esp, esp, carte, immagini, conf, exact)

    # Immagine di riserva: stessa carta (codice o nome) in un'altra espansione
    # Nei Pokémon lo stesso nome indica carte diverse: si confronta il nome con gli attacchi
    def chiave(p):
        return p["name"] if gioco == "pokemon" else p["cod"] or p["k"]

    riserva = {}
    for p in prodotti:
        c = carte.get(p["idProduct"])
        if c and c[2]:
            riserva.setdefault(chiave(p), c[2])
    if gioco != "pokemon":
        for g in tcg:
            for k, rs in g["carte"].items():
                riserva.setdefault(k.lstrip("#") if con_codice else k, rs[0]["id"])
    for p in prodotti:
        c = carte.setdefault(p["idProduct"], ["", "", 0, ""])
        c[2] = c[2] or -riserva.get(chiave(p), 0)  # negativo = immagine di un'altra stampa
    for p in prodotti:
        if p["cod"]:
            carte.setdefault(p["idProduct"], ["", "", 0, ""])[0] = p["cod"]

    # Nomi giapponesi, per cercare su Mercari
    if gioco == "pokemon":
        specie = giapponese_pokemon(cache)
        noti = {}
        for p in prodotti:
            base = re.sub(r"\s*\[.*", "", p["name"])
            c = carte.setdefault(p["idProduct"], ["", "", 0, ""])
            if not c[3]:
                if base not in noti:
                    noti[base] = next((base.replace(n, j).replace(" ", "") for n, j in specie
                                       if re.search(rf"(?<!\w){re.escape(n)}(?!\w)", base)), "")
                c[3] = noti[base]
    elif gioco == "yugioh":
        for p in prodotti:
            if p["k"] in ja:
                carte.setdefault(p["idProduct"], ["", "", 0, ""])[3] = ja[p["k"]]

    for i, t in prezzi_usa.items():
        carte[i] = [*carte.get(i, ["", "", 0, ""]), t]
    validi = {p["idProduct"] for p in prodotti}
    carte = {i: c for i, c in carte.items() if i in validi and any(c)}
    scrivi(CATALOGO / f"{gioco}.json", {"esp": esp, "carte": carte})
    n = len(prodotti)
    con_nome = sum(len(ps) for e, ps in per_esp.items() if esp[e][0])
    print(f"{gioco}: {n} carte, {len(per_esp)} espansioni ({sum(1 for e in per_esp if esp[e][0])} con nome, "
          f"{con_nome / n:.0%} delle carte), immagine esatta {sum(1 for c in carte.values() if c[2] > 0) / n:.0%}, "
          f"di altra stampa {sum(1 for c in carte.values() if c[2] < 0) / n:.0%}, "
          f"TCGplayer {len(prezzi_usa) / n:.0%}, numero {sum(1 for c in carte.values() if c[0]) / n:.0%}, jp {sum(1 for c in carte.values() if c[3]) / n:.0%}")


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--cache", type=Path, default=Path(".cache"))
    a.add_argument("giochi", nargs="*", default=list(GIOCHI))
    a = a.parse_args()
    for gioco in a.giochi or GIOCHI:
        costruisci(gioco, a.cache)
