"""Costruisce dati/catalogo/*.json: nomi delle espansioni, numeri, rarità, immagini e nomi giapponesi.

I file pubblici di Cardmarket contengono solo id e nome della carta. Rarità, versione e prodotto TCGplayer
vengono dalle fonti che dichiarano l'id Cardmarket: CardTrader (dettagli.py) e TCGdex (Pokémon). Per le altre
carte si confronta ogni espansione con TCGCSV (tutti) e YAML Yugi (Yu-Gi-Oh!). Come si decide: rarita.py.
Uso: python scripts/catalogo.py [--cache CARTELLA] [gioco ...]
"""
import argparse
import csv
import gzip
import io
import json
import re
import subprocess
import tarfile
import time
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

import rarita
from comune import ATTIVI, CATALOGO, GIOCHI, cardmarket, codice, norm, scarica, scrivi

# Giochi in cui il nome Cardmarket contiene il codice della carta: la rarità stampata dipende dal codice
CON_CODICE = {"onepiece", "dragonball", "digimon", "gundam", "finalfantasy"}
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
            if categoria in (17, 20, 63):  # Force of Will, Weiss Schwarz e Digimon: "BT3-071 R", la rarità segue il numero
                num = num.split(" ")[0]
            if categoria == 24:  # Final Fantasy: "15-119C" ha la rarità in coda
                num = re.sub(r"(\d)[A-Z]$", r"\1", num)
            r = {"id": p["productId"], "num": num, "rar": ext.get("Rarity", ""), "nome": p["name"], "cat": categoria}
            for k in {norm(p["name"]), "#" + num}:
                carte[k].append(r)
        if carte:
            nome = re.sub(r"^[A-Za-z0-9.-]{1,10}:\s+", "", g["name"])
            out.append({"id": gid, "nome": nome, "sigla": g.get("abbreviation") or "", "data": g["publishedOn"][:10],
                        "lingua": "JP" if categoria == 85 else "EN", "carte": carte})
    return out


def migliori(espansioni, gruppi, chiavi_di, date_esp, codici=None):
    """Per ogni espansione: (punteggio, gruppo) più simile per insieme di carte.

    codici: {espansione: codici stampati noti con certezza}. Distinguono i set usciti uguali in inglese e in
    giapponese, che per insieme di carte sono identici. Senza codici noti si preferisce il giapponese: CardTrader
    e TCGplayer coprono quasi tutte le edizioni inglesi. A parità completa decide il nome, mai il caso.
    """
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
        voti = [v for v in voti if v[0] >= SOGLIA]
        noti = (codici or {}).get(e) or set()

        def ordine(v):
            g = gruppi[v[1]]
            provato = bool(noti) and sum(c in g["codici"] for c in noti) > len(noti) / 2
            return (not provato, -round(v[0], 2), giorni(date_esp[e], g["data"]),
                    codici is not None and g["lingua"] != "JP", g["nome"], g["lingua"], g["id"])

        voti.sort(key=ordine)
        out[e] = [(s, gruppi[i]) for s, i in voti[:4] if s >= SOGLIA]
    return out


def giorni(a, b):
    try:
        return abs((date.fromisoformat(a) - date.fromisoformat(b)).days)
    except ValueError:
        return 99999


# ---------------------------------------------------------------- Pokémon

def leggi_tcgdex(cache):
    """Espansioni e carte con id Cardmarket. Si legge l'archivio git: aprire 40.000 file uno a uno è lentissimo."""
    base = cache / "tcgdex.git"
    if not base.exists():
        subprocess.run(["git", "clone", "-q", "--bare", "--depth", "1",
                        "https://github.com/tcgdex/cards-database.git", str(base)], check=True)
    tar = subprocess.run(["git", "-C", str(base), "archive", "HEAD", "data", "data-asia"], check=True, capture_output=True).stdout
    with tarfile.open(fileobj=io.BytesIO(tar)) as z:
        testi = {m.name: z.extractfile(m).read().decode("utf-8") for m in z if m.isfile() and m.name.endswith(".ts")}
    esp, carte = {}, {}
    for percorso, t in sorted(testi.items()):
        parti = percorso[:-3].split("/")
        asia = parti[0] == "data-asia"
        if len(parti) == 3:
            blocco = re.search(r"\bname:\s*\{(.*?)\n\s*\}", t, re.S)
            nomi = dict(re.findall(r"""['"]?([a-z-]+)['"]?:\s*["'`](.+?)["'`],?\s*$""", blocco[1] if blocco else "", re.M))
            nome = nomi.get("ja" if asia else "en") or parti[-1]
            sigla = re.search(r"\bid:\s*[\"'](.+?)[\"']", t)
            sigla = sigla[1] if sigla else parti[-1]
            m = re.search(r"cardmarket:\s*(\d+)", t)
            if m:
                d = re.search(r"\d{4}-\d\d-\d\d", t)
                uff = re.search(r"official:\s*[\"'](.+?)[\"']", t)
                esp.setdefault(int(m[1]), [nome, uff[1] if uff else sigla, "JP" if asia else "EN", d[0] if d else ""])
        elif len(parti) == 4:
            ja = re.search(r"name:\s*\{[^}]*?\bja:\s*[\"'`](.+?)[\"'`],?\s*\n", t)
            rar = re.search(r"\n\s*rarity:\s*[\"'](.+?)[\"']", t)
            for b in re.findall(r"thirdParty:\s*\{([^}]*)\}", t):
                cm = re.search(r"cardmarket:\s*(\d+)", b)
                if cm:
                    tp = re.search(r"tcgplayer:\s*(\d+)", b)
                    carte.setdefault(int(cm[1]), {"num": parti[-1], "rar": rar[1] if rar else "", "tcg": int(tp[1]) if tp else 0,
                                                  "ja": ja[1] if ja else "", "jp": asia})
    return esp, carte


def leggi_scryfall(cache):
    """Carte Magic con id Cardmarket: numero, rarità, versione, prodotto TCGplayer e set."""
    f = cache / "scryfall.jsonl.gz"
    if not f.exists():
        h = {"Accept": "application/json"}
        elenco = json.loads(scarica("https://api.scryfall.com/bulk-data", headers=h))["data"]
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(scarica(next(x["jsonl_download_uri"] for x in elenco if x["type"] == "default_cards"), headers=h))
    bordi = {"borderless": "Borderless"}
    cornici = {"extendedart": "Extended Art", "showcase": "Showcase", "etched": "Foil Etched", "inverted": "", "shatteredglass": "Shattered Glass"}
    promo = {"prerelease": "Prerelease", "promopack": "Promo Pack", "surgefoil": "Surge Foil", "galaxyfoil": "Galaxy Foil",
             "ripplefoil": "Ripple Foil", "halofoil": "Halo Foil", "silverfoil": "Silver Foil", "rainbowfoil": "Rainbow Foil",
             "raisedfoil": "Raised Foil", "fracturefoil": "Fracture Foil", "manafoil": "Mana Foil", "confettifoil": "Confetti Foil",
             "firstplacefoil": "First Place Foil", "doublerainbow": "Double Rainbow", "textured": "Textured Foil", "gilded": "Gilded Foil",
             "serialized": "Serialized", "buyabox": "Buy-a-Box", "boxtopper": "Box Topper", "bundle": "Bundle", "fnm": "FNM",
             "judgegift": "Judge Gift", "gameday": "Game Day", "playerrewards": "Player Rewards", "arenaleague": "Arena League",
             "planeswalkerdeck": "Planeswalker Deck", "japanshowcase": "Japan Showcase", "poster": "Poster", "scroll": "Scroll",
             "embossed": "Embossed", "thick": "Thick", "stepandcompleat": "Step-and-Compleat", "storechampionship": "Store Championship"}
    carte = {}
    with gzip.open(f, "rt", encoding="utf-8") as righe:
        for r in righe:
            if not r.startswith("{"):
                continue
            c = json.loads(r.rstrip().rstrip(","))
            if not c.get("cardmarket_id"):
                continue
            v = [bordi.get(c.get("border_color"), "")] + [cornici.get(x, "") for x in c.get("frame_effects") or []] \
                + [promo.get(x, "") for x in c.get("promo_types") or []]
            if c.get("full_art") and not any(v):
                v.append("Full Art")
            carte.setdefault(c["cardmarket_id"], {
                "num": c["collector_number"], "rar": c["rarity"].capitalize(), "tcg": c.get("tcgplayer_id") or c.get("tcgplayer_etched_id") or 0,
                "ja": "", "jp": False, "ver": " · ".join(dict.fromkeys(x for x in v if x)),
                "set": (c["set_name"], c["set"].upper(), c["released_at"])})
    return carte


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
    altre = defaultdict(set)  # rarità dello stesso set nelle altre lingue occidentali e in coreano
    for c in d:
        for lingua in ("de", "fr", "it", "es", "pt", "ko"):
            for s in (c.get("sets") or {}).get(lingua) or []:
                altre[s["set_name"], (c.get("name") or {}).get("en")].add(tuple(s.get("rarities") or []))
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
                ovunque = et == "EN" and altre.get((s["set_name"], nomi["en"])) in (None, {tuple(rar)})
                g["carte"][k] += [{"id": 0, "num": s["set_number"], "rar": r, "ovunque": ovunque} for r in rar or [""]]
    for g in sets.values():
        g["sigla"] = g["sig"].most_common(1)[0][0]
    return ja, list(sets.values())


# ---------------------------------------------------------------- costruzione

def codici_noti(per_esp, tcg):
    """Yu-Gi-Oh!: codici stampati ("DP2-EN015") delle carte che CardTrader collega a un prodotto TCGplayer."""
    f = CATALOGO / "cardtrader" / "yugioh.json"
    carte = json.loads(f.read_text(encoding="utf-8"))["carte"] if f.exists() else {}
    num = {r["id"]: r["num"] for g in tcg for rs in g["carte"].values() for r in rs if r["num"]}
    return {e: {num[c[4]] for p in ps if (c := carte.get(str(p["idProduct"]))) and c[4] in num} for e, ps in per_esp.items()}


def coda(num):
    """Ultima cifra del numero di carta: "OP07-040a", "063/101" e "DB1-040" -> 40, 63, 40."""
    num = num or ""
    # "D-BT10/FFR12EN" e "UMA/W106-E014SP" hanno il numero dopo la barra, "063/101" prima
    m = re.findall(r"\d+", num.split("/")[-1 if re.match(r"[A-Z][\w-]*/", num) and not re.match(r"[A-Z]+\d+/[A-Z]+\d+$", num) else 0])
    return int(m[-1]) if m else None


def edizioni_pokemon(per_esp, esp):
    """Raccolte che nessuna fonte collega: codice stampato nelle versioni CardTrader (set cinesi, mazzi dei Mondiali)
    e nomi verificati uno a uno (espansioni.json). Restituisce {espansione: "promo" | "mazzo" | "codici" | ""}."""
    f = CATALOGO / "cardtrader" / "pokemon.json"
    ct = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {"ver": [], "carte": {}}
    tipi = {}
    for e, ps in per_esp.items():
        conta = Counter()
        for p in ps:
            b = ct["carte"].get(str(p["idProduct"]))
            conta.update(set(re.findall(r"(?<![\w.])(C(?:S|BB)[A-Z]*\d[\w.]*|WCD \d{4})(?![\w.])", ct["ver"][b[3]])) if b else ())
        for codice_set, n in conta.most_common(1):
            if n < len(ps) / 2:
                continue
            uscita = (esp.get(e) or [""] * 4)[3]
            if codice_set.startswith("WCD"):
                esp[e] = [f"World Championship Decks {codice_set[4:]}", codice_set, "EN", uscita]
                tipi[e] = "mazzo"
            else:
                nome = (esp.get(e) or [""])[0]
                esp[e] = [nome or f"Edizione cinese {codice_set}", codice_set, "ZH", uscita]
    for e, (nome, sigla, lingua, tipo) in json.loads((CATALOGO / "espansioni.json").read_text(encoding="utf-8")).items():
        if int(e) in per_esp:
            vecchia = esp.get(int(e)) or [""] * 4
            esp[int(e)] = [nome, sigla, lingua, vecchia[3]]
            tipi[int(e)] = tipo
    return tipi


# Lingue in cui il prodotto TCGplayer (inglese o giapponese) non è la stessa carta
ALTRE_LINGUE = {"ZH", "TW", "ID", "TH", "IDTH"}


def senza_simbolo(per_esp, esp, dati):
    """Set giapponesi e simili stampati senza simbolo di rarità (High Class Pack, Start Deck...).

    Lì CardTrader e TCGplayer scrivono spesso "Common" o la rarità della ristampa. Si riconoscono perché per la
    maggior parte delle carte almeno una fonte dice esplicitamente "nessuna rarità". Fanno eccezione le carte
    numerate oltre il totale del set, che la rarità ce l'hanno. Si toccano solo le carte su cui le fonti litigano.
    """
    for e, ps in per_esp.items():
        if esp[e][2] in ("EN", ""):
            continue
        totali = Counter(int(m[2]) for p in ps if (m := re.search(r"(\d+)/(\d+)\b", dati[p["idProduct"]]["num"])))
        totale = totali.most_common(1)[0][0] if totali else 0
        dentro = [c for p in ps if (c := dati[p["idProduct"]])["voti"] and c["voti"][0][1] != 9 and 0 < (coda(c["num"]) or 0) <= totale]
        nessuna = [c for c in dentro if any(v[1] == "N" for v, _ in c["voti"])]
        if len(dentro) >= 20 and len(nessuna) >= 0.6 * len(dentro):
            for c in nessuna:
                if rarita.vota(c["voti"])[1]:
                    continue
                c["voti"] = [(v, 9) for v, _ in c["voti"] if v[1] == "N"][:1]
            for p in ps:
                c = dati[p["idProduct"]]
                if (coda(c["num"]) or 0) > totale and not rarita.vota(c["voti"])[1] and any(v[2] >= 3 for v, _ in c["voti"]):
                    c["voti"] = [(v, p_) for v, p_ in c["voti"] if v[2] >= 3]


def raccolte_uniformi(per_esp, ct, esiti, dati):
    """Raccolte in cui CardTrader dà a tutte le carte la stessa categoria, Promo o Fixed: vale anche per le poche
    che non ha. Prime versioni e successive si contano a parte (almeno 10 carte, 90% uguali). Provata togliendo una
    carta alla volta: giusta in 16.707 casi su 16.817."""
    for ps in per_esp.values():
        visti, prime, altre = set(), [], []
        for p in sorted(ps, key=lambda p: p["idProduct"]):
            (altre if p["name"] in visti else prime).append(p["idProduct"])
            visti.add(p["name"])
        for ids in (prime, altre):
            tipi = Counter({"Promo": "Promo", "Oversized": "Promo", "Fixed": rarita.FISSA}.get(ct["rar"][ct["carte"][str(i)][2]])
                           for i in ids if str(i) in ct["carte"])
            if tipi.total() >= 10:
                tipo, n = tipi.most_common(1)[0]
                if tipo and n >= 0.9 * tipi.total():
                    for i in ids:
                        if not esiti[i][1] and not dati[i]["voti"]:
                            esiti[i] = [tipo, True]


# Stessa uscita in lingue diverse: vale la rarità su cui le edizioni note concordano
GEMELLE = {6604: (6602, 6603)}


def ristampe_pokemon(per_esp, esp, dati, esiti, tipi):
    """Completa le carte senza una prova propria partendo da quelle che ce l'hanno.

    1. Versioni aggiunte più tardi a un set inglese (timbri, buste, mazzi): ristampano la carta base, con lo stesso
       numero e lo stesso simbolo. Giusto in 630 casi su 641. La versione resta da verificare.
    2. Edizioni asiatiche: se la stessa carta (nome e attacchi) ha una sola rarità base sia nei set giapponesi sia in
       quelli inglesi, è molto probabilmente quella: giusto in 2.879 casi su 2.947 sulle edizioni cinesi note.
       È una deduzione e viene segnata come tale.
    """
    diretta = {i for i, c in dati.items() if c["voti"] and esiti[i][1]}
    base = {"JP": defaultdict(dict), "EN": defaultdict(dict), "ZH": defaultdict(dict)}
    for e, ps in per_esp.items():
        if esp[e][2] in base and "Promo" not in esp[e][0]:
            for p in sorted(ps, key=lambda p: p["idProduct"]):
                v = rarita.nome("pokemon", esiti[p["idProduct"]][0])
                if p["idProduct"] in diretta and v and v[1] in ("C", "U", "R"):
                    base[esp[e][2]][p["name"]].setdefault(e, v)
    def per_nome(ps):
        g = defaultdict(list)
        for p in sorted(ps, key=lambda p: p["idProduct"]):
            g[p["name"]].append(p)
        return g

    for e, note in GEMELLE.items():
        altre = [per_nome(per_esp.get(x, ())) for x in note]
        for nome, vs in per_nome(per_esp.get(e, ())).items():
            for n, p in enumerate(vs):
                r = {esiti[a[nome][n]["idProduct"]][0] if len(a[nome]) == len(vs) and esiti[a[nome][n]["idProduct"]][1] else "" for a in altre}
                if len(r) == 1 and "" not in r and not esiti[p["idProduct"]][1]:
                    esiti[p["idProduct"]] = [r.pop(), True]
                    dati[p["idProduct"]]["dedotta"] = True
    for e, ps in per_esp.items():
        gruppi = per_nome(ps)
        for nome, vs in gruppi.items():
            prima = vs[0]["idProduct"]
            if esp[e][2] == "EN" and tipi.get(e) != "promo" and prima in diretta and esiti[prima][0] != "Promo":
                for p in vs[1:]:
                    i = p["idProduct"]
                    if not esiti[i][1] and not dati[i]["voti"] and giorni(p["dateAdded"][:10], vs[0]["dateAdded"][:10]) > 90:
                        esiti[i], dati[i]["num"] = [esiti[prima][0], True], dati[prima]["num"]
                        dati[i]["ristampa"] = True
            elif esp[e][2] not in ("EN", "JP") and not esiti[prima][1] and not dati[prima]["voti"]:
                jp, en, zh = (list(base[l][nome].values()) if nome in base[l] else [] for l in ("JP", "EN", "ZH"))
                note_ = jp + en or zh
                # Le carte GX, V, ex... hanno sempre una rarità alta: lì basta una fonte (40 casi su 40)
                speciale = re.search(r"\b(GX|V|VMAX|VSTAR|EX|ex)$", nome.split(" [")[0])
                if note_ and len({v[1] for v in jp + en + zh}) == 1 and (jp and (en or zh) or speciale and note_[0][1] == "R"):
                    esiti[prima] = [Counter(v[0] for v in note_).most_common(1)[0][0], True]
                    dati[prima]["dedotta"] = True


def risolvi(gioco, per_esp, esp, fonti, tcg, dex, tipi):
    """Rarità, versione, numero e prodotto TCGplayer di ogni carta.

    {id: {"rar", "certa", "ver", "vercerta", "num", "tcg", "foto"}}. foto = prodotto TCGplayer con la stessa immagine.
    """
    f = CATALOGO / "cardtrader" / f"{gioco}.json"
    ct = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {"rar": [], "ver": [], "carte": {}}
    schede = Counter(x[0] for x in ct["carte"].values())
    prodotti = {r["id"]: r for g in tcg for rs in g["carte"].values() for r in rs}
    bandai = gioco in CON_CODICE
    if gioco not in ("pokemon", "yugioh", "onepiece", "dragonball"):
        rarita.registra(gioco, [*ct["rar"], *{r["rar"] for r in prodotti.values()}, *{d["rar"] for d in dex.values()}])
    tutti = [p for ps in per_esp.values() for p in ps]

    def rar(testo, i):
        return rarita.nome(gioco, testo, esp[esp_di[i]][2] == "JP")

    esp_di = {p["idProduct"]: p["idExpansion"] for p in tutti}
    nomi_cm = {p["idProduct"]: p["name"] for p in tutti}
    aggiunte = {p["idProduct"]: p["dateAdded"] for p in tutti}
    dati = {}
    for p in tutti:
        i = p["idProduct"]
        lingua = esp[esp_di[i]][2]
        b = ct["carte"].get(str(i))
        d = dex.get(i)
        lettere = re.sub(r"\W", "", p["name"]).lower()
        c = dati[i] = {"rar": "", "certa": False, "ver": "", "vercerta": True, "num": "", "tcg": 0, "foto": 0, "voti": [], "fissa": None}
        cr, cv, scritte, num = "", "", [], p["cod"]
        if b:
            cr, cv = ct["rar"][b[2]], ct["ver"][b[3]]
            num = num or b[1]
            scritte, c["ver"] = rarita.versione(gioco, cv, b[1], esp[esp_di[i]][1])
        # Il prodotto TCGplayer vale solo se il numero di carta coincide
        t = None
        for x in (b[4] if b else 0, d["tcg"] if d else 0):
            r = prodotti.get(x)
            if r and not t and (coda(r["num"]) is None or coda(num or (d and d["num"])) in (None, coda(r["num"]))):
                t = r
        if t:
            c["foto"] = t["id"]
            straniero = gioco == "pokemon" and lingua in ("EN", "JP") and (t["cat"] == 85) != (lingua == "JP")
            # Una scheda CardTrader con più id unisce edizione inglese e giapponese: il prodotto TCGplayer è l'inglese
            if not straniero and lingua not in ALTRE_LINGUE and not (b and schede[b[0]] > 1 and lingua == "JP"):
                c["tcg"] = t["id"]
            if not c["ver"] and not (d and "ver" in d):
                c["ver"] = " · ".join(v for x in re.findall(r"\(([^)]*)\)", t["nome"])
                                      for v in [rarita.versione(gioco, x, t["num"])[1]] if v and re.sub(r"\W", "", v).lower() not in lettere)
        if d and d.get("ver"):
            c["ver"] = d["ver"] if not c["ver"] or c["ver"].lower() in d["ver"].lower() else c["ver"]
        if gioco == "yugioh":
            c["num"] = t["num"] if t else ""
        elif gioco == "pokemon":
            interi = re.findall(r"\b[A-Za-z]{0,5}\d+/[A-Za-z0-9-]+", cv)
            c["num"] = interi[-1] if interi else (t and t["num"]) or (b and b[1]) or (d["num"] if d else "")
        else:
            c["num"] = p["cod"] or (b and b[1].strip()) or (d and d["num"]) or (t and t["num"]) or ""

        voti = c["voti"]
        if gioco == "digimon":
            cr, scritte = "", []  # le rarità Digimon di CardTrader non corrispondono a quelle stampate
        diretti = [v for v in (rar(cr, i), *(rar(x, i) for x in scritte)) if v and v[1]]
        for v in dict.fromkeys(diretti):
            voti.append((v, 1 / len({x[1] for x in diretti})))
        dal_tcg, dal_dex = t and rar(t["rar"], i), d and rar(d["rar"], i)
        if gioco == "pokemon":
            speciale = next((v for v in diretti if v[1] == "P"), None)
            if speciale:  # Promo e Oversized indicano da dove viene la carta: prevalgono sulla rarità originale
                c["voti"] = [(speciale, 9)]
                continue
            if b and cr == "Fixed" and any(v[1] != "N" for v in diretti):
                voti[:] = [(v, 1) for v in dict.fromkeys(diretti) if v[1] != "N"]  # "Fixed" è generico, la versione no
            elif b and cr == "Fixed":
                voti[:] = [(v, 0.5 if v[1] == "N" else p_) for v, p_ in voti]
                c["fissa"] = lingua != "JP" and not (dal_dex and dal_dex[1] == "N") and not (dal_tcg and dal_tcg[1] == "N")
            for v, asia in ((dal_tcg, t and t["cat"] == 85), (dal_dex, False)):
                if v and not (diretti and v[1] == "P"):
                    p_ = 1
                    if cr == "Fixed" and asia and v[1] in "CUR" and v[2] < 3:
                        p_ = 0.4  # TCGplayer scrive "Common" anche per le carte giapponesi senza simbolo di rarità
                    if v[1] == "N" and any(x[2] >= 3 for x in diretti):
                        p_ = 0.5  # TCGdex usa "None" anche quando non sa
                    voti.append((v, p_))
        else:
            if dal_dex:
                voti.append((dal_dex, 1))
            if dal_tcg:
                voti.append((dal_tcg, 1))
            elif not diretti and rar(cr, i):
                voti.append((rar(cr, i), 1))
            if gioco == "onepiece" or gioco == "dragonball" and re.match(r"F|SB|E", p["cod"]):
                speciale = next((v for v in diretti if v[1] in ("SP", "T", "G")), None)
                if speciale:
                    c["voti"] = [(speciale, 9)]

    if bandai:  # la rarità stampata dipende dal codice, uguale per tutte le versioni
        per_codice = defaultdict(Counter)
        visti = {(r["num"], r["id"], r["rar"]) for g in tcg for rs in g["carte"].values() for r in rs}
        for n, _, x in visti:
            v = rarita.nome(gioco, x)
            if v and v[1] not in ("", "SP", "T", "G") and v[2] == 1:
                per_codice[n][v] += 1
        for p in tutti:
            b = ct["carte"].get(str(p["idProduct"]))
            v = b and gioco != "digimon" and rarita.nome(gioco, ct["rar"][b[2]])
            if p["cod"] and v and v[1] not in ("", "SP", "T", "G", "F") and v[2] == 1:
                per_codice[p["cod"]][v] += 1
        for p in tutti:
            c, voti = dati[p["idProduct"]], per_codice.get(p["cod"])
            if voti and p["cod"] and c["voti"][:1] != [] and c["voti"][0][1] == 9:
                continue
            if voti and p["cod"]:
                v, n = voti.most_common(1)[0]
                if n >= 0.75 * sum(voti.values()):
                    c["voti"].append((v, 1))

    if gioco == "pokemon":
        senza_simbolo(per_esp, esp, dati)
    esiti = {i: list(rarita.vota(c["voti"])) for i, c in dati.items()}

    # Candidate dalle liste dei set, per nome o codice: valgono solo se l'espansione è riconosciuta bene,
    # cioè se dove abbiamo anche una prova diretta le due coincidono
    gruppi, attese, liste = defaultdict(list), {}, {}
    for e, ps in per_esp.items():
        for fonte in fonti:
            if fonte[e]:
                liste.setdefault(e, []).append(fonte[e][0][1])
        for p in ps:
            gruppi[e, p["cod"] or p["name"]].append(p["idProduct"])
            k = (e, p["cod"] or p["name"])
            for g in liste.get(e, []) if k not in attese else ():
                rs = g["carte"].get("#" + p["cod"]) if p["cod"] else g["carte"].get(p["k"])
                if rs:
                    attese[k] = (rs, [rar(r["rar"], p["idProduct"]) for r in rs], g)
                    break
    if gioco == "yugioh":  # carte che Cardmarket chiama con un nome diverso dalla lista
        for e, ps in per_esp.items():
            if e not in liste or esp[e][2] != "JP":
                continue
            g = liste[e][0]
            numeri = defaultdict(set)
            for k, rs in g["carte"].items():
                if rs and not rs[0].get("aggiunta"):
                    numeri[coda(rs[0]["num"])].add(k)
            fila = sorted({p["name"]: min(gruppi[e, p["name"]]) for p in ps}.items(), key=lambda x: x[1])
            if None in numeri or any(len(v) > 1 for v in numeri.values()):
                continue
            for j, chiave in rarita.per_posizione([norm(n) for n, _ in fila], {n: next(iter(v)) for n, v in numeri.items()}).items():
                k = (e, fila[j][0])
                if k not in attese and len(g["carte"][chiave]) == len(gruppi[k]):
                    attese[k] = (g["carte"][chiave], [rar(r["rar"], fila[j][1]) for r in g["carte"][chiave]], g)
    prove = defaultdict(lambda: [0, 0])
    for k, ids in gruppi.items():
        rs, poss, _ = attese.get(k, ((), (), None))
        if len(ids) == len(rs) == 1 and esiti[ids[0]][1] and poss[0] and dati[ids[0]]["voti"]:
            v = rarita.nome(gioco, esiti[ids[0]][0]) or ("", "", 0)
            if v[1] and v[1] != "P":
                prove[k[0]][0] += v[1] == poss[0][1]
                prove[k[0]][1] += 1

    def affidabile(e):
        ok, n = prove[e]
        if n >= 5:
            return ok >= 0.95 * n
        # Senza prove dirette serve un set quasi identico
        somiglia = max((f[e][0][0] for f in fonti if f[e]), default=0)
        return esp[e][2] in ("EN", "JP") and ok == n and (n > 0 or gioco in ("pokemon", "yugioh") or somiglia >= 0.8)

    if gioco == "yugioh":  # la lista ufficiale delle rarità di quel numero vota insieme alle altre fonti
        buone = {k: [v for v in poss if v] for k, (_, poss, _) in attese.items() if affidabile(k[0]) and all(poss)}
        for k, poss in buone.items():
            nomi_k = {v[0] for v in poss}
            for i in gruppi[k]:
                # CardTrader chiama "Secret Parallel" la Prismatic Secret giapponese, cioè la Starlight
                if "Starlight Rare" in nomi_k and "Secret Parallel Rare" not in nomi_k and any(v[0] == "Secret Parallel Rare" for v, _ in dati[i]["voti"]):
                    dati[i]["voti"] = [(rarita.nome(gioco, "Starlight Rare"), 1)]
                if dati[i]["voti"]:
                    esiti[i] = list(rarita.vota(dati[i]["voti"], poss))
        rarita.per_esclusione(gruppi, esiti, buone)

    def altra_lingua(e, rs):
        """Edizione di un set in un'altra lingua (portoghese, coreana...): qualunque sia, la rarità è la stessa."""
        return (gioco == "yugioh" and esp[e][2] == "ALT" and prove[e][1] < 5 and "Hidden Arsenal" not in esp[e][0]
                and fonti[0][e] and fonti[0][e][0][0] >= 0.9 and all(r.get("ovunque") for r in rs))

    def liste_concordi(e, nome):
        """Edizione straniera di una carta con una sola versione: la rarità, se ogni lista molto simile al set dice la stessa.
        Provata sulle edizioni note: 201 giuste su 201."""
        rs = [tuple(r["rar"] for r in g["carte"][norm(nome)]) for s, g in fonti[0][e] if s >= 0.9 and g["carte"].get(norm(nome))]
        v = rarita.nome(gioco, rs[0][0]) if len(set(rs)) == 1 and len(rs[0]) == 1 else None
        return v and v[0]

    listino = {x["idProduct"]: x.get("avg30") or x.get("trend") or 0 for x in cardmarket("prezzi", GIOCHI[gioco]["cm"])[0]}
    prezzo = listino.get
    minimo = {x["idProduct"]: x.get("low") or 0 for x in cardmarket("prezzi", GIOCHI[gioco]["cm"])[0]}
    f = CATALOGO / "dedotte.json"
    tutte = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    prima = tutte.get(gioco, {})
    # Ordine delle versioni imparato set per set
    noto = json.loads((CATALOGO / "ordini.json").read_text(encoding="utf-8"))
    f_ordini, ordini, regolari = noto.get(gioco, {}), {}, set()
    numerazione = {}  # 16 = V.1 è l'ultimo id, 32 = non si sa se V.1 è il primo o l'ultimo
    if gioco == "yugioh":
        per_set, inglesi = defaultdict(list), defaultdict(list)
        for k, ids in gruppi.items():
            per_set[k[0]].append((sorted(ids), k))
            nomi_k = tuple(v[0] for v in attese.get(k, ((), (), None))[1] if v)
            if esp[k[0]][2] == "EN" and len(ids) == len(nomi_k) == len(set(nomi_k)) > 1 and affidabile(k[0]):
                inglesi[k[0], nomi_k].append(k)
        for (_, nomi_k), ks in inglesi.items():
            if o := rarita.ordine_nel_set(nomi_k, [[prezzo(i) or 0 for i in sorted(gruppi[k])] for k in ks]):
                ordini.update(dict.fromkeys(ks, o))
        for e, fila in per_set.items():
            if esp[e][2] == "EN":  # qui la rarità viene da CardTrader: l'ordine serve solo quando si contraddice
                continue
            fila.sort()
            scritto, doppie = f_ordini.get(str(e), []), noto["yugioh_illustrazioni"].get(str(e), {})
            carte_set = []
            for ids, k in fila:
                nomi_k = [v[0] for v in attese.get(k, ((), (), None))[1] if v]
                if str(len(ids)) in doppie and nomi_k and len(nomi_k) != len(ids):  # più illustrazioni con la stessa rarità ("*" = la prima della lista)
                    nomi_k = [nomi_k[0] if n == "*" else n for n in doppie[str(len(ids))]]
                elif len(nomi_k) != len(ids):
                    nomi_k = None
                elif set(nomi_k) & rarita.DI_PUNTA and set(nomi_k) & {"Ultimate Rare", "Collector's Rare"} and not set(nomi_k) <= set(scritto):
                    nomi_k = None  # quale delle due viene prima cambia da un set all'altro
                else:
                    nomi_k = rarita.in_scala(nomi_k, scritto)
                carte_set.append((nomi_k, [prezzo(i) or minimo.get(i) or 0 for i in ids]))
            inserite = sorted(aggiunte[i] for ids, _ in fila for i in ids)
            versi, regolare = rarita.versi(carte_set, .88 if "2022-05" <= inserite[len(inserite) // 2] < "2023-06-10" else .03)
            if regolare > .9:
                regolari.add(e)
            for (ids, k), (nomi_k, _), v in zip(fila, carte_set, versi):
                if v is not None and max(v, 1 - v) >= .95 and affidabile(e):
                    ordini[k] = nomi_k if v > .5 else nomi_k[::-1]
                    if v < .5:
                        numerazione.update(dict.fromkeys(ids, 16))
                elif len(ids) > 1 and e not in regolari:
                    numerazione.update(dict.fromkeys(ids, 32))
        for e, inizi in noto["yugioh_blocchi"].items():  # set con prima tutte le carte di una rarità, poi quelle della successiva
            for ids, k in per_set[int(e)]:
                base = [v[0] for v in attese.get(k, ((), (), None))[1] if v and v[0] in ("Super Rare", "Ultra Rare")]
                if base:
                    r = [next(r for da, r in reversed(inizi) if i >= da) for i in ids]
                    ordini[k] = [base[0] if x == "*" else x for x in r]
        # Versioni aggiuntive (seconde stampe, altri colori) di carte che in lista hanno una sola rarità
        uniche = defaultdict(dict)
        for k, ids in gruppi.items():
            rs, poss, _ = attese.get(k, ((), (), None))
            if len(ids) > len(rs) > 0 and all(poss) and len({v[0] for v in poss}) == 1 and affidabile(k[0]):
                uniche[k[0]][k] = poss[0]
        for e, carte_e in uniche.items():
            dette = {k: [v[1] for i in gruppi[k] if dati[i]["voti"]
                         for v in [rarita.nome(gioco, rarita.vota(dati[i]["voti"])[0])] if v and v[1]] for k in carte_e}
            if rarita.concordi({k: v[1] for k, v in carte_e.items()}, dette):
                ordini.update({k: [v[0]] * len(gruppi[k]) for k, v in carte_e.items()})
    for k, ids in gruppi.items():
        rs, poss, g = attese.get(k, ((), (), None))
        unici = list(dict.fromkeys(v[0] for v in poss if v))
        for i in ids:
            if not esiti[i][0]:
                certa = len(unici) == 1 and all(poss) and (len(ids) == len(rs) and affidabile(k[0]) or altra_lingua(k[0], rs))
                esiti[i] = ["|".join(unici), certa]
                if gioco == "yugioh" and not certa and len(ids) == 1 and esp[k[0]][2] == "ALT" and (r := liste_concordi(*k)):
                    esiti[i] = [r, True]
            stessa_lingua = g and esp[k[0]][2] == g["lingua"]
            if len(ids) == len(rs) == 1 and rs[0]["id"] and stessa_lingua and affidabile(k[0]) and not dati[i]["foto"]:
                dati[i]["tcg"] = dati[i]["foto"] = rs[0]["id"]
        ordine = ordini.get(k)
        if ordine:
            for i, r in zip(sorted(ids), ordine):  # CardTrader si contraddice: vale la rarità confermata dall'ordine del set
                if dati[i]["voti"] and not esiti[i][1] and r in esiti[i][0].split("|"):
                    esiti[i] = [r, True]
        aperte = [i for i in ids if not esiti[i][1] and not dati[i]["voti"]]
        if ordine:
            for i, r in zip(sorted(ids), ordine):
                if i in aperte and r != "?":
                    esiti[i], dati[i]["dedotta"] = [r, True], True
        elif len(aperte) == len(ids) > 1 and affidabile(k[0]) and not (gioco == "yugioh" and esp[k[0]][2] != "EN"):
            dedotte = rarita.deduci(gioco, ids, poss, prezzo)
            nomi_poss = {v[0] for v in poss if v}
            # Una deduzione già fatta resta: i prezzi cambiano ogni giorno, la carta no
            if not dedotte and all(prima.get(str(i)) in nomi_poss for i in ids):
                dedotte = {i: prima[str(i)] for i in ids}
            for i, r in dedotte.items():
                esiti[i] = [r, True]
                dati[i]["dedotta"] = True
        # Versioni che restano indistinguibili tra loro
        uguali = Counter((esiti[i][0], dati[i]["ver"], coda(dati[i]["num"])) for i in ids)
        for i in ids:
            if len(ids) > 1 and uguali[esiti[i][0], dati[i]["ver"], coda(dati[i]["num"])] > 1:
                dati[i]["vercerta"] = False
    if gioco == "yugioh":
        di_gruppo = {i: k for k, ids in gruppi.items() for i in ids}
        for e, ps in per_esp.items():
            if esp[e][2] != "EN" and e not in regolari:
                continue
            intervalli = rarita.blocchi({p["idProduct"]: esiti[p["idProduct"]][0] for p in ps if esiti[p["idProduct"]][1]})
            for p in ps if intervalli else ():
                i = p["idProduct"]
                r = None if esiti[i][1] or dati[i]["voti"] else rarita.dal_blocco(i, intervalli, [v[0] for v in attese.get(di_gruppo[i], ((), ()))[1] if v])
                if r:
                    esiti[i], dati[i]["dedotta"], dati[i]["vercerta"] = [r, True], True, len(gruppi[di_gruppo[i]]) == len(attese[di_gruppo[i]][1])
    nuove = {str(i): esiti[i][0] for i, c in sorted(dati.items()) if c.get("dedotta") and gioco != "pokemon"}
    if nuove or prima:
        scrivi(f, {**tutte, gioco: nuove})
    for i, e in esp_di.items() if gioco == "pokemon" else ():
        if re.search(r"\bCode Card\b", nomi_cm[i]):
            esiti[i], dati[i]["vercerta"], dati[i]["fissa"] = ["Codice online", True], True, None
        elif not esiti[i][1] and not dati[i]["voti"] and tipi.get(e) in ("promo", "mazzo"):
            esiti[i] = ["Promo" if tipi[e] == "promo" else rarita.FISSA, True]
        elif not esiti[i][1] and not dati[i]["voti"] and re.search(r"\bPromos?$|Promotional [Cc]ards$", esp[e][0]):
            esiti[i] = ["Promo", True]
    if gioco == "pokemon":
        raccolte_uniformi(per_esp, ct, esiti, dati)
        ristampe_pokemon(per_esp, esp, dati, esiti, tipi)
        for c in dati.values():
            if c.get("ristampa") and not c["ver"]:
                c["vercerta"] = False
    # {"id Cardmarket": ["rarità", "versione"]}, la versione si può omettere
    viste = json.loads((CATALOGO / "verificate.json").read_text(encoding="utf-8"))
    for i, c in dati.items():
        c["rar"], c["certa"] = esiti[i]
        c["numerazione"] = numerazione.get(i, 0)
        if gioco == "magic" and (m := re.search(r"^(Art Series):|\b(Token|Emblem)\b", nomi_cm[i])):
            c["rar"], c["certa"] = m[1] or m[2], True
        b = ct["carte"].get(str(i))
        tipo = ct["rar"][b[2]] if b else ""
        if str(i) in viste:  # controllata a mano su Cardmarket
            c["rar"], c["ver"], c["certa"], c["vercerta"] = *(viste[str(i)] + [c["ver"]])[:2], True, True
            c.pop("dedotta", None)
            continue
        tipo = {"AA": "Alternate Art", "P": "Promo"}.get(tipo, tipo)
        if tipo in ("Promo", "Alternate Art", "SP", "LK", "Oversized") and c["rar"] != tipo and (
                not c["ver"] and not (gioco == "digimon" and tipo == "Promo") or tipo in ("SP", "LK")):
            c["ver"] = " · ".join(x for x in (tipo, c["ver"]) if x)
        if c["rar"] == rarita.SENZA and c["fissa"]:
            c["rar"] = rarita.FISSA
    return dati


# Set giapponesi di Yu-Gi-Oh! con troppi nomi ancora provvisori per riconoscerli da soli: {espansione: liste}.
# Confermati dal numero di carte e dai titoli Cardmarket (dicembre 2026)
RICONOSCIUTE = {6760: ("Deck-Build Pack: Glorious Victors",),
                6666: ("Beyond the Brave", "Beyond the Brave +1 Expansion Pack")}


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

    con_codice = gioco in CON_CODICE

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

    esp, carte, ja, dex = {}, {}, {}, {}
    nomi = immagini
    if gioco == "pokemon":
        esp, dex = leggi_tcgdex(cache)
        carte = {i: [c["num"], "", c["tcg"], c["ja"]] for i, c in dex.items()}
        esp = {e: v for e, v in esp.items() if e in per_esp}
        for e, v in esp.items():
            if v[2] == "JP" and immagini[e] and immagini[e][0][1]["lingua"] == "JP":
                v[0] = immagini[e][0][1]["nome"]  # nome leggibile in caratteri latini
    if gioco == "magic":
        dex = leggi_scryfall(cache)
        for e, ps in per_esp.items():
            trovati = Counter(dex[p["idProduct"]]["set"] for p in ps if p["idProduct"] in dex).most_common(1)
            if trovati and trovati[0][1] > len(ps) / 2:
                nome, sigla, uscita = trovati[0][0]
                esp[e] = [nome, sigla, "EN", uscita]
    if gioco == "yugioh":
        ja, sets = leggi_yugi(cache)
        for g in sets:
            g["codici"] = {r["num"] for rs in g["carte"].values() for r in rs}
        nomi = migliori(chiavi_esp, sets, chiavi_gruppo, data_esp, codici_noti(per_esp, tcg))
        per_nome = {(g["nome"], g["lingua"]): g for g in sets}
        for e, (principale, *aggiunti) in RICONOSCIUTE.items():
            if (principale, "JP") in per_nome and e in per_esp:
                g = dict(per_nome[principale, "JP"])
                g["carte"] = dict(g["carte"])
                for n in aggiunti:
                    for k, rs in per_nome[n, "JP"]["carte"].items():
                        g["carte"].setdefault(k, [{**r, "aggiunta": True} for r in rs])
                nomi[e] = [(1.0, g)]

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

    tipi = edizioni_pokemon(per_esp, esp) if gioco == "pokemon" else {}
    for e in tipi:
        if not esp[e][0]:  # raccolta che somiglia a un set noto ma non lo è: niente numeri e foto presi da lì
            nomi[e] = immagini[e] = []

    # Numero e immagine dalle liste dei set. Con più versioni l'ordine degli id è solo un'ipotesi: va bene per la
    # foto, non per la rarità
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
                c[2] = c[2] or r["id"]

    for e in per_esp:
        for fonte in ([nomi, immagini] if nomi is not immagini else [immagini]):
            if fonte[e]:
                abbina(e, fonte[e][0][1])

    dati = risolvi(gioco, per_esp, esp, [nomi, immagini] if nomi is not immagini else [immagini], tcg, dex, tipi)
    for i, d in dati.items():
        c = carte.setdefault(i, ["", "", 0, ""])
        c[0], c[2] = d["num"] or c[0], d["foto"] or c[2]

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

    # [numero, rarità ("A|B" se in dubbio), foto, nome giapponese, prodotto TCGplayer, versione, dubbi (1 rarità, 2 versione, 4 foto, 8 rarità dedotta,
    # 16 versioni numerate al contrario degli id, 32 numero di versione ignoto)]
    for i, d in dati.items():
        c = carte.setdefault(i, ["", "", 0, ""])
        carte[i] = [c[0], d["rar"], c[2], c[3], d["tcg"], d["ver"], (not d["certa"]) + 2 * (not d["vercerta"]) + 4 * (not d["foto"]) + 8 * bool(d.get("dedotta")) + d["numerazione"]]
    validi = {p["idProduct"] for p in prodotti}
    carte = {i: c for i, c in carte.items() if i in validi and any(c)}
    scrivi(CATALOGO / f"{gioco}.json", {"esp": esp, "carte": carte})
    n = len(prodotti)
    con_nome = sum(len(ps) for e, ps in per_esp.items() if esp[e][0])
    print(f"{gioco}: {n} carte, {len(per_esp)} espansioni ({sum(1 for e in per_esp if esp[e][0])} con nome, "
          f"{con_nome / n:.0%} delle carte), immagine esatta {sum(1 for c in carte.values() if c[2] > 0) / n:.0%}, "
          f"di altra stampa {sum(1 for c in carte.values() if c[2] < 0) / n:.0%}, "
          f"TCGplayer {sum(1 for d in dati.values() if d['tcg']) / n:.0%}, "
          f"rarità certa {sum(1 for d in dati.values() if d['certa'] and not d.get('dedotta')) / n:.1%}, "
          f"dedotta {sum(1 for d in dati.values() if d.get('dedotta')) / n:.1%}, "
          f"versione da verificare {sum(1 for d in dati.values() if not d['vercerta']) / n:.1%}, numero {sum(1 for c in carte.values() if c[0]) / n:.0%}, jp {sum(1 for c in carte.values() if c[3]) / n:.0%}")


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--cache", type=Path, default=Path(".cache"))
    a.add_argument("giochi", nargs="*", default=list(ATTIVI))
    a = a.parse_args()
    for gioco in a.giochi or ATTIVI:
        costruisci(gioco, a.cache)
