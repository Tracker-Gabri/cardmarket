"""Decide rarità e versione di ogni carta confrontando più fonti.

Nessuna fonte è sempre giusta: su CardTrader, per esempio, capita "Common" su una scheda che nella versione
dice "Quarter Century Secret Rare". Ogni fonte collegata alla carta vota per una rarità; vince quella con più
voti. In caso di parità, o se manca una prova legata proprio a quella carta, il dato resta "da verificare" e
si elencano le possibilità.
"""
import math
import re
from collections import Counter, defaultdict

SENZA = "Senza rarità"
FISSA = "Rarità fissa (mazzo)"


def _tabella(*righe):
    """gruppo, rango, "nome=alias=alias; nome..." -> {alias minuscolo: (nome, gruppo, rango)}
    Nello stesso gruppo i nomi sono compatibili e vince il più specifico (rango più alto)."""
    t = {}
    for gruppo, rango, nomi in righe:
        for blocco in nomi.split(";"):
            alias = [a.strip() for a in blocco.split("=") if a.strip()]
            for a in alias:
                t[a.lower()] = (alias[0], gruppo, rango)
    return t


POKEMON = _tabella(
    ("C", 1, "Common"), ("C", 2, "Common Holo"), ("U", 1, "Uncommon"),
    ("R", 1, "Rare"), ("R", 2, "Holo Rare=Rare Holo=Super Rare Holo"),
    ("R", 3, "Ultra Rare; Shiny Holo Rare"), ("R", 4, "Secret Rare=Shiny Secret Rare"),
    ("R", 6, "Double Rare; Triple Rare; Super Rare; Illustration Rare=Art Rare; Character Rare; Character Super Rare;"
             "Special Illustration Rare=Special Illustraion Rare=Special Art Rare=Special Illustration;"
             "Hyper Rare; Mega Hyper Rare; Mega Ultra Rare; Mega Attack Rare; Rainbow Rare=Rainbow Secret Rare;"
             "Gold Secret Rare; Shiny Rare; Shiny Rare V; Shiny Rare VMAX; Shiny Ultra Rare;"
             "ACE SPEC Rare=Rare ACE=ACE Rare; Radiant Rare=Kagayaku; Amazing Rare; Prism Rare; Holo Rare V;"
             "Holo Rare VMAX; Holo Rare VSTAR; Rare Holo LV.X; Rare Prime; Rare BREAK; LEGEND=Rare Holo LEGEND;"
             "Shining=Rare Shining; Classic Collection; Pikachu Rare; Futuristic Rare; Black White Rare; RGB Rare;"
             "Trainer Rare; Full Art Trainer"),
    ("N", 1, "Senza rarità=Fixed=No Rarity=None"),
    ("P", 9, "Promo"), ("P", 10, "Oversized"))

YUGIOH = _tabella(
    ("C", 1, "Common"),
    ("C", 5, "Short Print; Super Short Print; Normal Rare; Normal Parallel Rare; Kaiba Corporation Common;"
             "Duel Terminal Normal Parallel Rare=Duel Terminal Common; Duel Terminal Technology Common;"
             "Duel Terminal Normal Rare Parallel Rare"),
    ("R", 1, "Rare"), ("R", 5, "Duel Terminal Rare Parallel Rare; Rare Parallel Rare; Kaiba Corporation Rare"),
    ("S", 1, "Super Rare"), ("S", 5, "Super Parallel Rare; Duel Terminal Super Parallel Rare; Millennium Super Rare"),
    ("U", 1, "Ultra Rare=UR"),
    ("U", 5, "Ultra Parallel Rare; Duel Terminal Ultra Parallel Rare; Duel Terminal Technology Ultra Rare=Duel Terminal Ultra Rare;"
             "Ultra Pharaoh's Rare=Ultra Rare (Pharaoh's Rare); Emblazoned Ultra Rare; Kaiba Corporation Ultra Rare;"
             "Millennium Ultra Rare; Ultra Rare (Special Blue Version); Ultra Rare (Special Purple Version);"
             "Silver Ultra Rare; Blue Ultra Rare; Red Ultra Rare; Green Ultra Rare; Purple Ultra Rare"),
    ("X", 1, "Secret Rare"),
    ("X", 5, "Prismatic Secret Rare; Secret Parallel Rare; Extra Secret Rare; Extra Secret Parallel Rare; 20th Secret Rare;"
             "Ultra Secret Rare; Emblazoned Secret Rare; Secret Pharaoh's Rare; Millennium Secret Rare;"
             "Duel Terminal Secret Parallel Rare; Secret Rare (Special Red Version); Secret Rare (Special Blue Version)"),
    ("SL", 1, "Starlight Rare=StR"), ("SL", 5, "10000 Secret Rare"), ("QC", 1, "Quarter Century Secret Rare"),
    ("PS", 1, "Platinum Secret Rare"), ("PL", 1, "Platinum Rare"), ("UT", 1, "Ultimate Rare"),
    ("UT", 5, "Prismatic Ultimate Rare"), ("CR", 1, "Collector's Rare=Collectors Rare=Collector's Rare Rare"),
    ("CR", 5, "Prismatic Collector's Rare"), ("GH", 1, "Ghost Rare"), ("GH", 5, "Ghost/Gold Rare; Holographic Rare; Holographic Parallel Rare"),
    ("G", 1, "Gold Rare"), ("G", 5, "Premium Gold Rare; Millennium Gold Rare"), ("GS", 1, "Gold Secret Rare"),
    ("SF", 1, "Starfoil Rare=Starfoil"), ("SH", 1, "Shatterfoil Rare=Shatterfoil"), ("MO", 1, "Mosaic Rare=Mosaic"),
    ("GM", 1, "Grand Master Rare"), ("MI", 1, "Millennium Rare"),
    ("", 1, "Parallel Rare; Special; Token; Oversized=Jumbo Oversized; Promo"))

# One Piece e Dragon Ball: la rarità è quella stampata, "Alternate Art" e simili sono versioni
BANDAI = _tabella(
    ("C", 1, "Common=C"), ("U", 1, "Uncommon=UC"), ("R", 1, "Rare=R"), ("S", 1, "Super Rare=SR"),
    ("X", 1, "Secret Rare=SEC=SCR"), ("L", 1, "Leader=L"), ("SP", 1, "Special Rare=SP=SPR"),
    ("SP", 5, "Special Leader Rare; Special Rare Signature"), ("T", 1, "Treasure Rare=TR"), ("G", 1, "God Rare"),
    ("D", 1, "DON!!"), ("CO", 1, "Concept Rare"), ("E", 1, "Expansion Rare"), ("ST", 1, "Starter Rare"), ("M", 1, "Merit"),
    ("F", 5, "Destroyer & Angel Rare; Giant Force Rare; Duo Power Rare; Iconic Attack Rare; Dragon Ball Rare;"
             "Infinite Saiyan Rare; Son Gohan Rare; Destruction Rare; Noble Hero Rare; Ignoble Villain Rare; Reboot Leader Rare"),
    ("F", 1, "Feature Rare"), ("", 1, "Promo=PR; Token"))

# Le sigle deboli (gruppo vuoto) dicono da dove viene la carta, non la rarità: valgono solo se non c'è altro
MAGIC = _tabella(
    ("C", 1, "Common=C"), ("U", 1, "Uncommon=U"), ("R", 1, "Rare=R"), ("M", 1, "Mythic Rare=Mythic=M"),
    ("", 1, "Terra base=L=Land=Basic Land; Token=T; Promo=P; Speciale=S=Special=Bonus"))

BASE = "Promo=P; Token; Oversized; Fixed; Special; Alternate Art=Alternative Art=AA; SP; LK; Starter Exclusive"
ALTRE = {
    "lorcana": [("", 1, BASE)],
    "riftbound": [("", 1, BASE)],
    "starwars": [("", 1, "Promo; Token; Oversized")],
    "fab": [("", 1, "Promo; Token"), ("G", 1, "Gold=Pirate Booty")],
    "sorcery": [("", 1, "Promo; Token; Curio")],
    "digimon": [("C", 1, "Common=C"), ("U", 1, "Uncommon=U"), ("R", 1, "Rare=R"), ("SR", 1, "Super Rare=SR"),
                ("SEC", 1, "Secret Rare=SEC"), ("", 1, "Promo=P")],
    "gundam": [("C", 1, "Common=C"), ("C", 5, "C+"), ("C", 6, "C++"), ("U", 1, "Uncommon=U"), ("U", 5, "U+"),
               ("R", 1, "Rare=R"), ("R", 5, "R+"), ("LR", 1, "Legend Rare=LR"), ("LR", 5, "LR+"), ("LR", 6, "LR++"), ("", 1, BASE)],
    "finalfantasy": [("", 1, "Promo")],
    "forceofwill": [("", 1, "Special; Fixed; Promo; Starter Exclusive"), ("R", 1, "Rare"), ("R", 2, "Double Rare"),
                    ("R", 5, "Ruler Rare; Sub Ruler Rare"), ("B", 1, "Magic Stone=Basic")],
    "cyberpunk": [("C", 1, "Common=C"), ("U", 1, "Uncommon=UC"), ("R", 1, "Rare=R"), ("E", 1, "Epic Rare=E"), ("N", 1, "Nova Rare=NR"),
                  ("S", 1, "Secret Rare=S"), ("I", 1, "Iconic Rare=IL=IO=IS"), ("", 1, "Promo")],
    # Su CardTrader "Frame Rare" raccoglie molte rarità diverse: vince il nome più preciso
    "vanguard": [("C", 1, "Common=C"), ("R", 1, "Rare=R"), ("R", 5, "R+"), ("RR", 1, "Double Rare=RR"), ("RRR", 1, "Triple Rare=RRR"),
                 ("SP", 1, "Special Parallel=SP"), ("H", 1, "Holo=H=Holo Rare"), ("SEC", 1, "Secret Rare=SEC=SCR"),
                 ("F", 1, "Frame Rare=FR; Special EX"), ("F", 5, "Double Frame Rare=FFR; Silver Rare=SR; Special Reprint (RE)=Special Reprint RE=RE"),
                 ("VR", 1, "Vanguard Rare=VR"), ("SVR", 1, "Special Vanguard Rare=SVR"), ("GR", 1, "Generation Rare=GR"),
                 ("SGR", 1, "Super Generation Rare=SGR"), ("RGR", 1, "Ragnarok Rare=Ragnarok Rare (RGR)=RGR"), ("SSR", 1, "Super Special Rare=SSR"),
                 ("ORR", 1, "Over RR=ORR"), ("OR", 1, "Origin Rare=OR"), ("SIR", 1, "Special Illustration Rare=Special Illustration Rare (SIR)=SIR"),
                 ("", 1, "Promo=PR; Token=T=T+; Trial Deck=Trial Deck (TD)=TD=Trial Deck Rare=TDR")],
    "weiss": [("C", 1, "Common=C"), ("U", 1, "Uncommon=U"), ("R", 1, "Rare=R"), ("RR", 1, "Double Rare=RR"), ("CC", 1, "Climax Common=CC"),
              ("CR", 1, "Climax Rare=CR"), ("TD", 1, "Trial Deck=TD"), ("PR", 1, "Promo=PR")],
    "wow": [("C", 1, "Common=C"), ("U", 1, "Uncommon=U"), ("R", 1, "Rare=R"), ("E", 1, "Epic=E"), ("L", 1, "Legendary=L")],
    "dragoborne": [("C", 1, "Common=C"), ("U", 1, "Uncommon=U"), ("R", 1, "Rare=R"), ("RR", 1, "Double Rare=RR"),
                   ("SCR", 1, "Secret Rare=SCR"), ("TD", 1, "Trial Deck=TD")],
}
TABELLE = {"pokemon": POKEMON, "yugioh": YUGIOH, "onepiece": BANDAI, "dragonball": BANDAI, "magic": MAGIC,
           **{g: _tabella(*r) for g, r in ALTRE.items()}}


def registra(slug, nomi):
    """Nei giochi senza una tabella completa ogni altra rarità usata dalle fonti vale come nome a sé."""
    t = TABELLE.setdefault(slug, {})
    for n in nomi:
        n = (n or "").replace("’", "'").strip()
        if n and n.lower() not in ("none", "unconfirmed", "-", "n/a"):
            t.setdefault(n.lower(), (n, "F", 5) if slug == "vanguard" else (n, n.lower(), 1))


def nome(slug, grezzo, giappone=False):
    """(nome, gruppo, rango) di una rarità scritta da una fonte, None se la fonte non la conosce."""
    g = (grezzo or "").replace("’", "'").replace("\xa0", " ").strip().lower()
    if slug == "yugioh" and giappone and g == "prismatic secret rare":
        g = "starlight rare"  # stesso trattamento, nome diverso nell'edizione giapponese
    return TABELLE[slug].get(g)


# ---------------------------------------------------------------- versioni

UGUALI = {"full-art": "Full Art", "full art": "Full Art", "pre-release stamped": "Pre-Release Stamp",
          "non holo": "Non-Holo", "reverse energy holo": "Energy Reverse Holo", "jumbo oversized": "Jumbo",
          "gold-stamped": "Gold Stamped", "manga panel alternate art": "Manga Alternate Art", "manga": "Manga Alternate Art",
          "sp": "", "spr": "", "slr": "", "scr": "", "tr": "", "gdr": "", "dbr": "", "cr": "", "utr": "", "pcr": "", "pur": "",
          "gmr": "", "esr": "", "eur": "", "ur": "", "unnumbered": "", "promo": "", "skill": "", "token": "", "asian": "Asian"}
NUMERO = re.compile(r"\(?(?<!\w)#?[A-Za-z]{0,6}\d{1,3}[a-z]?/[A-Z]{0,3}-?\w{1,6}\)?")


def versione(slug, testo, numero="", sigla=""):
    """(rarità scritte nella versione, versione leggibile). "Ultra Rare | OTS Stamp" -> (["Ultra Rare"], "OTS Stamp")"""
    rar, ver = [], []
    for pezzo in (testo or "").replace("\xa0", " ").split("|"):
        p = re.sub(r"\s+", " ", pezzo).strip(" ,-")
        if nome(slug, p):
            rar.append(p)
            continue
        if not re.match(r"WCD \d{4}$", p):
            p = NUMERO.sub("", p)
            p = re.sub(r"\bNo\.\s?\d+\w*|\bNo\.$", "", p).strip(" ,-")
        if nome(slug, p):
            rar.append(p)
            continue
        if p.lower() in UGUALI:
            p = UGUALI[p.lower()]
        # Resti di numerazione: "7", "SV4", "SA 019", "DL2", "V1", "©1996"
        if (not p or p.lower() == sigla.lower() or re.fullmatch(r"©\s?\d{4}.*|V\d|[\d. ]+", p)
                or re.fullmatch(r"[A-Za-z]{0,6}[\d.]*[A-Za-z+]{0,3}-?\s?[A-Z]{0,4}\d+[a-z]?", p) and not re.match(r"(19|20)\d\d$", p)
                or re.sub(r"\W", "", p).lower() == re.sub(r"\W", "", numero).lower()):
            continue
        if p not in ver:
            ver.append(p)
    return rar, " · ".join(ver)


# ---------------------------------------------------------------- voto

def vota(voti, possibili=()):
    """voti: [(nome, gruppo, rango), peso]. possibili: rarità note per quel numero di carta, appoggiano chi le nomina.
    Restituisce (nome, True) se c'è una vincitrice, altrimenti ("A|B", False)."""
    forti = [(v, p) for v, p in voti if v and v[1]]
    if not forti:
        deboli = [v for v, _ in voti if v]
        return (deboli[0][0], True) if deboli else ("", False)
    peso, nomi = Counter(), defaultdict(Counter)
    for (n, g, r), p in forti:
        peso[g] += p
        nomi[g][n, r] += p
    for g in dict.fromkeys(v[1] for v in possibili if v):
        peso[g] += 1
        for n, gg, r in possibili:
            if gg == g:
                nomi[g][n, r] += 0  # ammessa, ma da sola non decide
    ordine = peso.most_common()
    primi = [g for g, p in ordine if p == ordine[0][1]]
    scelti = []
    for g in primi:
        ammessi = {n for n, gg, _ in possibili if gg == g}
        detti = Counter({k: p for k, p in nomi[g].items() if p})
        if ammessi and not {n for n, _ in detti} & ammessi:
            # Nessuno ha usato il nome preciso: se per quel numero ne esiste uno solo è lui
            scelti += [ammessi.pop()] if len(ammessi) == 1 else sorted(ammessi)
        else:
            pool = {k: p for k, p in detti.items() if not ammessi or k[0] in ammessi} or detti
            scelti.append(max(pool, key=lambda k: (k[1], pool[k]))[0])
    return "|".join(dict.fromkeys(scelti)), len(scelti) == 1


# ---------------------------------------------------------------- gruppi di versioni

def per_esclusione(gruppi, esiti, attese):
    """gruppi: carte con lo stesso nome nella stessa espansione. attese: {gruppo: rarità esistenti per quel numero}.

    - se resta una sola carta senza prova e una sola rarità libera, è quella;
    - se due carte hanno la stessa rarità ma sulla carta ne esistono altrettante diverse, nessuna delle due è certa.
    """
    for k, ids in gruppi.items():
        poss = [n for n, _, _ in attese.get(k, ())]
        if not poss:
            continue
        certe = [i for i in ids if esiti[i][1]]
        libere = Counter(poss)
        libere.subtract(esiti[i][0] for i in certe)
        restano = [n for n in dict.fromkeys(poss) if libere[n] > 0]
        aperte = [i for i in ids if not esiti[i][1]]
        doppie = [i for i in certe if libere[esiti[i][0]] < 0]
        if len(poss) == len(ids) and doppie and restano:
            for i in doppie:
                esiti[i] = ["|".join(dict.fromkeys([esiti[i][0], *restano])), False]
        elif aperte and restano and len(ids) == len(poss):
            for i in aperte:
                if len(restano) == 1:
                    esiti[i] = [restano[0], True]
                elif not esiti[i][0] or "|" not in esiti[i][0]:
                    esiti[i] = ["|".join(restano), False]


# ---------------------------------------------------------------- deduzione da ordine e prezzo

# Weiss Schwarz: dalla più comune alla più rara. Le rarità dello stesso gradino non si distinguono così
# Restano fuori i set premium con rarità "N": lì TCGplayer è più generico di Cardmarket
SCALA_WEISS = {**dict.fromkeys(("Common", "Uncommon", "Rare", "Double Rare", "Climax Common", "Climax Rare", "Trial Deck"), 1),
               "SR": 2, "RRR": 2, "SP": 3, "SSP": 4}


def deduci(slug, ids, poss, prezzo):
    """{id: rarità} se le versioni si riconoscono da ordine e prezzo, altrimenti {}.

    Cardmarket numera V.1, V.2... dalla rarità più bassa alla più alta. Da solo non basta: si accetta solo se il
    prezzo medio sale di almeno un quarto a ogni versione. Sulle Yu-Gi-Oh! di cui conosciamo la risposta la regola
    è giusta nel 99,3% dei casi (2.835 su 2.856, dicembre 2026); con quattro o più versioni sbaglia e non si usa.
    """
    nomi = [v[0] for v in poss if v]
    if slug not in ("yugioh", "weiss") or not 2 <= len(ids) <= 3 or len(nomi) != len(ids) or len(poss) != len(ids) or len(set(nomi)) < len(nomi):
        return {}
    if slug == "weiss":
        gradini = [SCALA_WEISS.get(n, 0) for n in nomi]
        if 0 in gradini or len(set(gradini)) < len(gradini):
            return {}
        nomi.sort(key=SCALA_WEISS.get)
    else:
        nomi = ordine_naturale(nomi)
    ids = sorted(ids)
    prezzi = [prezzo(i) for i in ids]
    if not all(prezzi) or any(b < a * 1.25 for a, b in zip(prezzi, prezzi[1:])):
        return {}
    return dict(zip(ids, nomi))


# ---------------------------------------------------------------- ordine delle versioni in un set

DI_PUNTA = {"Quarter Century Secret Rare", "Starlight Rare", "20th Secret Rare"}


def ordine_naturale(nomi):
    """Le versioni come le numera Cardmarket: come nell'elenco ufficiale, ma Secret sempre prima di Ultimate."""
    nomi = list(nomi)
    if "Secret Rare" in nomi and "Ultimate Rare" in nomi and nomi.index("Ultimate Rare") < nomi.index("Secret Rare"):
        nomi.remove("Ultimate Rare")
        nomi.insert(nomi.index("Secret Rare") + 1, "Ultimate Rare")
    return nomi


def ordine_nel_set(nomi, prezzi):
    """Ordine delle rarità valido per tutte le carte di un set che esistono nelle stesse rarità, None se incerto.

    Dentro un set Cardmarket inserisce le versioni sempre nello stesso ordine (98,9% dei gruppi noti), quindi basta
    capirlo dai prezzi dell'insieme. prezzi: una lista per carta, in ordine di id; servono almeno 3 carte complete.
    - 2 o 3 versioni: il prezzo mediano deve salire di un quarto a ogni passo, e salire nell'80% delle carte.
      Provato sui set noti: 2.697 giuste su 2.718.
    - Base, Secret, Ultimate e una rarità di punta: base e Secret sono le prime due; delle altre la più cara è quella
      di punta. Schema confermato dai titoli Cardmarket di sei set (dicembre 2026).
    """
    buoni = [p for p in prezzi if all(p)]
    if len(buoni) < 3:
        return None
    n = len(nomi)
    if n in (2, 3):
        passi = [sorted(p[k + 1] / p[k] for p in buoni)[len(buoni) // 2] for k in range(n - 1)]
        salgono = sum(all(b > a for a, b in zip(p, p[1:])) for p in buoni)
        return ordine_naturale(nomi) if min(passi) >= 1.25 and salgono >= 0.8 * len(buoni) else None
    punta = [x for x in nomi if x in DI_PUNTA]
    base = [x for x in nomi if x in ("Super Rare", "Ultra Rare")]
    resto = [x for x in nomi if x == "Holographic Rare"]
    if len(punta) == len(base) == 1 and set(nomi) == {*punta, *base, *resto, "Secret Rare", "Ultimate Rare"}:
        terza = sum(p[2] > p[3] * 1.25 for p in buoni)
        quarta = sum(p[3] > p[2] * 1.25 for p in buoni)
        if max(terza, quarta) >= 0.7 * len(buoni):
            return [*base, "Secret Rare", *([*punta, "Ultimate Rare"] if terza > quarta else ["Ultimate Rare", *punta]), *resto]
    return None


RARITA_BASE = {"Common", "Rare", "Super Rare", "Ultra Rare", "Normal Parallel Rare", "Short Print", "Normal Rare"}


def blocchi(noti):
    """In alcuni set Cardmarket inserisce prima tutte le carte di una rarità, poi tutte quelle della successiva.

    noti: {id: rarità}. Restituisce {rarità o "base": (primo id, ultimo id)} se gli intervalli non si toccano.
    Provata togliendo una carta alla volta: giusta in 7.215 casi su 7.224.
    """
    b = defaultdict(list)
    for i, r in noti.items():
        b["base" if r in RARITA_BASE else r].append(i)
    b = {r: (min(v), max(v)) for r, v in b.items() if len(v) >= 5}
    fila = sorted(b.values())
    return b if len(b) >= 2 and all(a[1] < c[0] for a, c in zip(fila, fila[1:])) else {}


def dal_blocco(i, intervalli, nomi):
    """Rarità della carta i secondo il blocco in cui cade, None se non è univoca. nomi: rarità possibili della carta."""
    trovati = [r for r, (a, z) in intervalli.items() if a <= i <= z]
    if len(trovati) != 1:
        return None
    adatti = [n for n in dict.fromkeys(nomi) if (n in RARITA_BASE if trovati[0] == "base" else n == trovati[0])]
    return adatti[0] if len(adatti) == 1 else None


# ---------------------------------------------------------------- set inseriti "a serpentina"

# Dalla rarità più bassa alla più alta, come Cardmarket numera V.1, V.2...
SCALA = {n: i for i, n in enumerate((
    "Common", "Normal Rare", "Short Print", "Rare", "Normal Parallel Rare", "Rare Parallel Rare", "Super Rare", "Super Parallel Rare",
    "Ultra Rare", "Ultra Parallel Rare", "Millennium Rare", "Millennium Super Rare", "Millennium Ultra Rare", "Gold Rare",
    "Premium Gold Rare", "Secret Rare", "Secret Parallel Rare", "Gold Secret Rare", "Extra Secret Rare", "Collector's Rare",
    "Ultimate Rare", "20th Secret Rare", "Starlight Rare", "Quarter Century Secret Rare", "Holographic Rare"))}
GRADINO = {"Super Rare": 1, "Ultra Rare": 1, "Super Parallel Rare": 2, "Ultra Parallel Rare": 2,
           "Common": 3, "Rare": 3, "Normal Rare": 3, "Short Print": 3}


def in_scala(nomi, scritto=()):
    """Le rarità di una carta dalla più bassa alla più alta, None se non si sa. scritto: ordine noto per quel set."""
    nomi = list(nomi)
    if len(set(nomi)) < len(nomi):
        return None
    if set(nomi) <= set(scritto):
        return [n for n in scritto if n in nomi]
    return sorted(nomi, key=SCALA.get) if all(n in SCALA for n in nomi) else None


def _continua(fine, nomi):
    """(la carta può continuare dal basso, dall'alto) se la precedente è finita con la rarità "fine"."""
    basso, alto = fine == nomi[0], fine == nomi[-1]
    if not basso and not alto and fine in GRADINO:
        basso, alto = GRADINO[fine] == GRADINO.get(nomi[0]), GRADINO[fine] == GRADINO.get(nomi[-1])
    return basso, alto


def _sale(prezzi):
    """Quanto i prezzi indicano un ordine crescente (logaritmo delle probabilità, positivo = crescente).

    Tarato sui set in ordine crescente: con tre o più prezzi mai contrari in circa 1.200 carte (sopra la soglia 1),
    con due prezzi contrari nel 12% dei casi se la differenza è piccola, meno del 2% se è grande.
    """
    p = [math.log(x) if x else None for x in prezzi]
    d = [b - a for n, a in enumerate(p) for b in p[n + 1:] if a is not None and b is not None]
    if not d:
        return 0.
    forza = 1.6 * sum(d) / len(d) * min(len(d), 2) ** .5
    peso, tetto = (1, 4.5) if len(d) == 1 else (3.5, 7)
    return max(-tetto, min(tetto, peso * forza))


def versi(carte, serpentina=.88):
    """Probabilità che gli id di ogni carta vadano dalla rarità più bassa alla più alta.

    Quasi tutti i set giapponesi inseriti da Cardmarket tra maggio 2022 e giugno 2023 sono "a serpentina": ogni carta
    comincia dalla rarità con cui è finita la precedente, quindi V.1 (la rarità più bassa) è a volte il primo id e a
    volte l'ultimo. Il modello unisce questa catena ai prezzi e sceglie per ogni set tra serpentina e ordine crescente.

    carte: [(rarità dal basso all'alto o None, prezzi)] in ordine di id, comprese le carte con una sola versione.
    serpentina: probabilità iniziale che il set sia di quel tipo.
    Prove (dicembre 2026): 40 giuste su 40 dove CardTrader dà la risposta, 21 su 22 sui prezzi letti nelle pagine
    Cardmarket, 95% indovinando il verso senza guardare il prezzo della carta (dove l'ordine è certo i prezzi
    concordano al 96%).
    """
    def attacco(j, crescente):
        nomi, prima = carte[j][0], carte[j - 1][0] if j else None
        if not prima:
            return .8 if j else .9
        basso, alto = _continua(prima[-1] if crescente else prima[0], nomi)
        if len(prima) == 1:
            return .985 if basso and not alto else .93
        return .97 if basso and not alto else .03 if alto and not basso else .9

    multi = [bool(n) and len(n) > 1 for n, _ in carte]
    forza = [_sale(p) if m else 0. for m, (_, p) in zip(multi, carte)]
    prova = [(1 / (1 + math.exp(f)), 1 / (1 + math.exp(-f))) for f in forza]  # (decrescente, crescente)
    avanti, prec, somiglia = [], (0., 1.), math.log(serpentina)
    for j, m in enumerate(multi):
        if m:
            su = sum(prec[v] * attacco(j, v) for v in (0, 1))
            q = ((1 - su) * prova[j][0], su * prova[j][1])
            somiglia += math.log(sum(q))
            prec = (q[0] / sum(q), q[1] / sum(q))
        else:
            prec = (0., 1.)
        avanti.append(prec)
    catena, dopo = [None] * len(carte), (1., 1.)
    for j in range(len(carte) - 1, -1, -1):
        if not multi[j]:
            dopo = (1., 1.)
            continue
        x = [avanti[j][v] * dopo[v] for v in (0, 1)]
        catena[j] = x[1] / sum(x)
        q = [attacco(j, v) * prova[j][1] * dopo[1] + (1 - attacco(j, v)) * prova[j][0] * dopo[0] for v in (0, 1)]
        dopo = (q[0] / sum(q), q[1] / sum(q))
    c = .98 if serpentina > .5 else .995
    dritto = [c * p[1] / (c * p[1] + (1 - c) * p[0]) if m else None for m, p in zip(multi, prova)]
    regolare = math.log(1 - serpentina) + sum(math.log(c * p[1] + (1 - c) * p[0]) for m, p in zip(multi, prova) if m)
    peso = 1 / (1 + math.exp(max(-50., min(50., somiglia - regolare))))
    return [None if c is None else peso * d + (1 - peso) * c for c, d in zip(catena, dritto)], peso


def per_posizione(gruppi, numeri):
    """Carte con un nome diverso dalla lista ufficiale, riconosciute dal posto che occupano nel set.

    Cardmarket inserisce le carte in ordine di numero. gruppi: [chiave del nome] in ordine di id. numeri: {numero: chiave}.
    Restituisce {posizione: chiave della lista}. Provata togliendo una carta alla volta: 21.007 giuste, nessuna sbagliata.
    """
    dove = {k: n for n, k in numeri.items()}
    noti = [(j, dove[k]) for j, k in enumerate(gruppi) if k in dove]
    if len(noti) < 5 or sum(b[1] > a[1] for a, b in zip(noti, noti[1:])) < len(noti) - 1:
        return {}
    fuori, usate = {}, set(gruppi)
    tappe = [(-1, min(numeri) - 1), *noti]
    for (j, n), (jj, nn) in zip(tappe, tappe[1:]):
        if jj - j == nn - n:
            for x in range(1, jj - j):
                k = numeri.get(n + x)
                if k and k not in usate:
                    fuori[j + x] = k
    return fuori


def concordi(gruppi, noti, minimo=5):
    """Vero se nel set le versioni aggiuntive (altre stampe, altri colori) hanno sempre la rarità della lista.

    gruppi: {carta: rarità unica in lista}. noti: {carta: [rarità dichiarate da una fonte per le sue versioni]}.
    Servono almeno 5 conferme e nessuna smentita, o il 98% su 30. Provata una carta alla volta: 2.102 giuste su 2.107.
    """
    esiti = [r == gruppi[k] for k, rs in noti.items() for r in rs]
    return len(esiti) >= minimo and all(esiti) or len(esiti) >= 30 and sum(esiti) >= .98 * len(esiti)
