# Da dove riprendere (28 dicembre 2026)

Sito: https://tracker-gabri.github.io/cardmarket/ (pubblicato dal ramo `main`).
Questo ramo, `lavori-in-corso`, contiene il lavoro non ancora finito: **non unirlo a `main` prima delle verifiche**.

## Richieste dell'utente
- Caricare sempre su GitHub ogni modifica. Rispondere in italiano. Il sito si usa da più dispositivi e lo vedranno anche amici.
- **Rarità e versioni precise per tutte le carte dei 4 giochi**, alt art, foil e parallel comprese. Se un dato è dubbio, scrivere "da verificare" invece di una rarità forse sbagliata.
- Nella scheda della carta, grafico dell'andamento per sito, con anche TCGplayer (USA) e storico dal 2024.

## Fatto
- `main`: sito, prezzi Cardmarket e CardTrader, grafico, archivio storico giornaliero (`scripts/storico.py`).
- Secret `CARDTRADER_TOKEN` già impostato su GitHub: non va reinserito.
- `scripts/dettagli.py` + workflow "Dettagli carte": legge da CardTrader, per ogni id Cardmarket, numero, rarità, versione, id TCGplayer e nome della foto, e scrive `dati/catalogo/cardtrader.json` su `main`. Era stato avviato: controllare con `gh run list --workflow dettagli.yml` se è finito e se il file c'è, altrimenti rilanciarlo.
- Solo in questo ramo, provati in parte: `scripts/tcgplayer.py`, `collega()` in `scripts/catalogo.py`, linea TCGplayer in `site/index.html`, passo storico spostato prima del catalogo in `aggiorna.yml`.

## Da fare
1. **Rarità.** Il catalogo attuale assegna una sola rarità anche quando il numero ne ha più d'una. In Yu-Gi-Oh! sono circa 15.100 carte, più 13.500 senza rarità. Esempio segnalato: Exodia DL2-089, id 732689 e 732690, entrambe "Ultra Rare", mentre esistono Ultra Rare e Ultra Parallel Rare.
   - In `prezzi.py`, i dati di `cardtrader.json` per id Cardmarket devono prevalere su quelli del catalogo.
   - Se CardTrader non ha la carta e ci sono più rarità possibili (YAML Yugi, `rarities`), mostrarle tutte con "da verificare".
   - `abbina()` in `catalogo.py` abbina più versioni per ordine di id: non è una prova, non usarlo come dato certo.
   - Mostrare la versione (Alternate Art, Pirate Foil, Pre-Release...) in elenco e scheda, e renderla cercabile.
2. **Collegamento TCGplayer.** Usare `tcg_player_id` di CardTrader al posto degli abbinamenti per prezzo di `collega()`. Attenzione: una scheda CardTrader può avere più id Cardmarket (edizione inglese e giapponese) e l'id TCGplayer è dell'inglese.
3. **Prezzi CardTrader per lingua.** Nelle schede con più id Cardmarket il minimo mescola le lingue. Separarlo con la proprietà `*_language` delle offerte e l'espansione Cardmarket.
4. **Storico TCGplayer dal 2024.** `strumenti/scarica_archivio_tcg.py CARTELLA` (un file a settimana, il più recente per primo). Il server accetta una richiesta ogni 5 secondi e ogni data va scaricata una volta sola. Poi `pip install py7zr numpy` e `python scripts/tcgplayer.py importa CARTELLA`, che crea `dati/storico/tcgplayer.npz` da aggiungere al ramo `storico`.
5. **Storico Cardmarket Pokémon.** Le date disponibili su Internet Archive sono in `strumenti/date_*.txt`, indirizzo `https://web.archive.org/web/<data>id_/https://downloads.s3.cardmarket.com/productCatalog/priceGuide/price_guide_6.json`. Salvare come `6_AAAAMMGG.json` (Yu-Gi-Oh! `3_...`) e importare con `strumenti/importa_archive_org.py CARTELLA_PROGETTO CARTELLA_FILE`. Controllare prima quali giorni sono già nel ramo `storico`.
6. Verificare Exodia DL2 e un campione per ogni gioco, provare su PC e telefono, poi unire a `main` e pubblicare.
7. **eBay**: account sviluppatore in attesa di approvazione. Poi servono i secret `EBAY_CLIENT_ID` e `EBAY_CLIENT_SECRET`, inseriti dall'utente con `gh secret set`, mai in chat.

Il ramo `storico` contiene i prezzi passati: non cancellarlo. Prima di modificarlo, scaricarlo e assicurarsi che il workflow "Aggiorna prezzi" non sia in corso.
