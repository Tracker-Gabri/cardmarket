# cardmarket: Listino Carte

Pagina: https://tracker-gabri.github.io/cardmarket/

Progetto personale, non affiliato a Cardmarket né agli altri siti e marchi citati.

Pagina web con tutte le carte singole di Pokémon, Yu-Gi-Oh!, Dragon Ball e One Piece presenti su Cardmarket (circa 192.000 stampe) e i prezzi a confronto. Si apre da qualsiasi telefono, tablet o PC.

## Da dove arrivano i prezzi

| Sito | Come | Serve una chiave? |
|---|---|---|
| Cardmarket | Listino pubblico giornaliero, tutte le carte | No |
| CardTrader | API ufficiale, offerta più bassa, aggiornamento a rotazione | Sì, `CARDTRADER_TOKEN` |
| eBay | API ufficiale, mediana degli annunci Compralo Subito su ebay.it, dalle carte di maggior valore; escluse quelle con più versioni (V.1, V.2), che la ricerca non distingue | Sì, `EBAY_CLIENT_ID` e `EBAY_CLIENT_SECRET` |
| Mercari JP | Nessuna API pubblica: link alla ricerca già in giapponese e prezzo in yen da scrivere a mano | No |

Senza chiave, CardTrader ed eBay mostrano un link di ricerca al posto del prezzo.

## Aggiungere le chiavi

Su GitHub: **Settings → Secrets and variables → Actions → New repository secret**, con i nomi della tabella. Non scriverle mai nei file del progetto.

- CardTrader: il token si crea dal proprio profilo, nelle impostazioni API.
- eBay: iscrizione gratuita su developer.ebay.com, poi chiavi "Production".

Poi **Actions → Aggiorna prezzi → Run workflow**.

## Aggiornamento

`.github/workflows/aggiorna.yml` gira ogni mattina, rigenera i prezzi e pubblica la pagina con GitHub Pages (**Settings → Pages → Source: GitHub Actions**). Il lunedì aggiorna anche il catalogo delle espansioni.

## Andamento dei prezzi

La scheda di ogni carta mostra un grafico con i prezzi dei vari siti nel tempo. `scripts/storico.py` salva un valore al giorno per 90 giorni, poi uno a settimana. L'archivio sta nel ramo `storico`: **non cancellarlo**, i giorni passati non si possono riscaricare.

I listini Cardmarket di Pokémon precedenti al 28 dicembre 2026 (e due di Yu-Gi-Oh!) vengono dall'Internet Archive. I prezzi Mercari scritti a mano restano sul dispositivo.

## Preferite

Le preferite e i prezzi Mercari restano sul singolo dispositivo. Il pulsante in fondo alla pagina crea un link per copiarli su un altro.

## Provarla sul PC

```
pip install numpy
python scripts/prezzi.py
python -m http.server 8765 -d site
```

`python scripts/catalogo.py` ricostruisce il catalogo da zero (circa 1.600 richieste, 15-30 minuti).

## Limiti noti

- I file pubblici di Cardmarket non contengono il nome delle espansioni, la rarità o le foto: sono abbinati in automatico e possono essere imprecisi.
- Il prezzo "da" di Cardmarket comprende ogni lingua e condizione.
- Dragon Ball comprende Super Masters e Fusion World; le serie più vecchie (Carddass, Panini) non sono nel listino.

Fonti: Cardmarket, [TCGdex](https://tcgdex.dev), [TCGCSV](https://tcgcsv.com), [YAML Yugi](https://github.com/DawnbrandBots/yaml-yugi), [PokéAPI](https://pokeapi.co).
