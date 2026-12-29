# cardmarket: Listino Carte

Pagina: https://tracker-gabri.github.io/cardmarket/

Progetto personale, non affiliato a Cardmarket né agli altri siti e marchi citati.

Pagina web con tutte le carte singole di Pokémon, Yu-Gi-Oh!, One Piece, Dragon Ball, Magic, Lorcana e Riftbound presenti su Cardmarket (circa 324.000 stampe) e i prezzi a confronto. Si apre da qualsiasi telefono, tablet o PC.

## Da dove arrivano i prezzi

| Sito | Come | Serve una chiave? |
|---|---|---|
| Cardmarket | Listino pubblico giornaliero, tutte le carte | No |
| CardTrader | API ufficiale, offerta più bassa, aggiornamento a rotazione; edizione inglese e giapponese separate | Sì, `CARDTRADER_TOKEN` |
| TCGplayer (USA) | Prezzo di mercato da tcgcsv.com, convertito in euro, solo nel grafico | No |
| eBay | API ufficiale, mediana degli annunci Compralo Subito su ebay.it, dalle carte di maggior valore; escluse quelle con più versioni (V.1, V.2), che la ricerca non distingue | Sì, `EBAY_CLIENT_ID` e `EBAY_CLIENT_SECRET` |
| Mercari JP | Nessuna API pubblica: link alla ricerca già in giapponese e prezzo in yen da scrivere a mano | No |

Senza chiave, CardTrader ed eBay mostrano un link di ricerca al posto del prezzo.

## Aggiungere le chiavi

Su GitHub: **Settings → Secrets and variables → Actions → New repository secret**, con i nomi della tabella. Non scriverle mai nei file del progetto.

- CardTrader: il token si crea dal proprio profilo, nelle impostazioni API.
- eBay: iscrizione gratuita su developer.ebay.com, poi chiavi "Production".

Poi **Actions → Aggiorna prezzi → Run workflow**.

## Giochi

I giochi mostrati sono elencati in `ATTIVI` (`scripts/comune.py` e `site/index.html`). Altri 16 giochi Cardmarket sono già pronti ma spenti: per riaccenderli basta aggiungerli ai due elenchi.

Le raccolte Pokémon che nessuna fonte collega (promo e mazzi cinesi, indonesiani, thailandesi...) hanno nome e lingua in `dati/catalogo/espansioni.json`, verificati con il codice stampato o il numero di carte.

## Lingue e foil

Cardmarket pubblica un solo prezzo per carta, non divide le lingue. I prezzi per lingua sono l'offerta più bassa su CardTrader in ciascuna lingua: si vedono nella scheda e si possono scegliere dal filtro. CardTrader non copre Weiss Schwarz, World of Warcraft, Star Wars Destiny, Battle Spirits Saga, The Spoils, My Little Pony e Dragoborne. Il prezzo foil (reverse per i Pokémon) viene da Cardmarket.

## Rarità e versioni

`scripts/rarita.py` mette a confronto le fonti legate a ogni carta: CardTrader e TCGdex (che indicano l'id Cardmarket), Scryfall (Magic, stesso id), TCGplayer (tramite l'id fornito da CardTrader) e YAML Yugi (rarità esistenti per ogni numero). Vince la maggioranza. Se le fonti si contraddicono, o nessuna indica quella precisa carta, la pagina elenca le possibilità con "da verificare". Per vederle tutte basta scrivere "da verificare" nella ricerca.

"Probabile" segna le rarità ricavate e non dichiarate da una fonte per quella precisa carta. Cardmarket numera le versioni (V.1, V.2...) dalla rarità più bassa alla più alta; le eccezioni set per set sono in `dati/catalogo/ordini.json`. Nei set giapponesi di Yu-Gi-Oh! inseriti tra maggio 2022 e giugno 2023 gli id vanno però "a serpentina" (una carta in ordine crescente, la successiva al contrario): `rarita.versi` ricostruisce il verso dalla catena e dai prezzi, e se non è sicuro al 95% la rarità resta "da verificare" e il numero di versione non si mostra. Per i Pokémon valgono invece le ristampe della stessa carta su cui le edizioni concordano. Ogni regola è stata provata sulle carte già note, i risultati sono scritti nel codice.

Una carta controllata di persona su Cardmarket si può confermare in `dati/catalogo/verificate.json`, con l'id che compare nell'indirizzo `idProduct=`:

```
{"123456": ["Ultra Rare"], "123457": ["Super Rare", "Alternate Art"]}
```

`scripts/dettagli.py` (workflow "Dettagli carte", ogni lunedì) scarica i dati CardTrader, poi `scripts/catalogo.py` ricostruisce il catalogo.

## Aggiornamento

`.github/workflows/aggiorna.yml` gira ogni mattina, rigenera i prezzi e pubblica la pagina con GitHub Pages (**Settings → Pages → Source: GitHub Actions**). Il lunedì aggiorna anche il catalogo delle espansioni.

## Andamento dei prezzi

La scheda di ogni carta mostra un grafico con i prezzi dei vari siti nel tempo. `scripts/storico.py` salva un valore al giorno per 90 giorni, poi uno a settimana. L'archivio sta nel ramo `storico`: **non cancellarlo**, i giorni passati non si possono riscaricare.

La linea TCGplayer parte da febbraio 2024, un valore a settimana, e segue sempre la stessa finitura di ogni prodotto (normale, holo, 1ª edizione...).

I listini Cardmarket di Pokémon precedenti al 28 dicembre 2026 (e due di Yu-Gi-Oh!) vengono dall'Internet Archive. I prezzi Mercari scritti a mano restano sul dispositivo.

## Preferite

Le preferite e i prezzi Mercari restano sul singolo dispositivo. Il pulsante in fondo alla pagina crea un link per copiarli su un altro.

## Provarla sul PC

```
pip install numpy
python scripts/prezzi.py
python -m http.server 8765 -d site
```

`python scripts/catalogo.py` ricostruisce il catalogo da zero (circa 4.000 richieste, 30-60 minuti).

## Limiti noti

- I file pubblici di Cardmarket non contengono il nome delle espansioni, la rarità o le foto. Nomi e foto sono abbinati in automatico e possono essere imprecisi.
- CardTrader non ha molte edizioni giapponesi di Yu-Gi-Oh!: quando un numero esiste in più rarità restano "da verificare".
- Il prezzo "da" di Cardmarket comprende ogni lingua e condizione.
- Le rarità Digimon di CardTrader sono sbagliate e non si usano: valgono quelle di TCGplayer.
- Flesh and Blood: Cardmarket separa normale e foil, CardTrader no. Quelle carte hanno "versione da verificare" e nessun prezzo CardTrader.
- Per The Spoils e My Little Pony nessuna fonte ha rarità o nomi delle espansioni.
- Dragon Ball comprende Super Masters e Fusion World; le serie più vecchie (Carddass, Panini) non sono nel listino.

Fonti: Cardmarket, [TCGdex](https://tcgdex.dev), [TCGCSV](https://tcgcsv.com), [YAML Yugi](https://github.com/DawnbrandBots/yaml-yugi), [PokéAPI](https://pokeapi.co).
