# Da dove riprendere (aggiornato il 28 dicembre 2026)

Sito: https://tracker-gabri.github.io/cardmarket/ (pubblicato dal ramo `main`). Il lavoro in corso sta nel ramo `lavori-in-corso`.

## Richieste dell'utente
- Caricare sempre su GitHub ogni modifica. Rispondere in italiano. Il sito si usa da più dispositivi e lo vedranno anche amici.
- **Rarità e versioni precise.** Se un dato è dubbio, scrivere "da verificare" con le possibilità, mai una rarità forse sbagliata.
- **Grafico:** punti uniti, nomi dei siti sopra il grafico da toccare per mostrarli o toglierli, non tutti insieme all'apertura.
- Tutte le carte di tutti i giochi, rarità corrette e prezzi in tutte le lingue, come su Cardmarket.

- **Solo sette giochi per ora:** Pokémon, Yu-Gi-Oh!, One Piece, Dragon Ball, Magic, Lorcana, Riftbound (`ATTIVI`). Gli altri 16 sono spenti ma i dati restano; My Little Pony e The Spoils non interessano.

## Fatto
- Tutti i 23 giochi Cardmarket: 454.273 carte, circa 386.000 rarità certe. `scripts/rarita.py`: voto tra CardTrader, Scryfall, TCGplayer, TCGdex e YAML Yugi. `dati/catalogo/verificate.json` contiene le conferme a mano e prevale su tutto.
- Prezzi per lingua (CardTrader) e foil (Cardmarket).
- `scripts/catalogo.py`, `risolvi()`: rarità, versione, numero e prodotto TCGplayer. Il prodotto TCGplayer viene dall'id di CardTrader, non più dai prezzi.
- `scripts/prezzi.py`: nelle schede CardTrader con più id Cardmarket le offerte giapponesi e inglesi sono separate.
- Storico TCGplayer settimanale da febbraio 2024 (`scripts/tcgplayer.py`, finitura fissa per prodotto) e listini Cardmarket da Internet Archive, nel ramo `storico`.

## Da fare
1. **Versioni ancora dubbie.** Per Yu-Gi-Oh! e Weiss Schwarz la rarità si deduce da ordine degli id e prezzo (`rarita.deduci`, 12.320 carte, segnate "probabile" e salvate in `dedotte.json`). Sulle Yu-Gi-Oh! note è giusta nel 99,3% dei casi. Non usarla dove il prezzo non sale o con più di 3 versioni: sbaglia spesso. Il titolo delle pagine Cardmarket contiene la rarità, ma il sito blocca i programmi: le carte viste dall'utente o nei titoli del motore di ricerca vanno in `verificate.json`.
2. **Rarità mancanti.** Weiss Schwarz (33% certe), World of Warcraft, Star Wars Destiny e Battle Spirits hanno solo TCGplayer, abbinato per nome del set. The Spoils e My Little Pony non hanno fonti. Servirebbe una fonte con l'id Cardmarket.
3. **Link Cardmarket per lingua** (`&language=N`): non verificabile in automatico perché Cardmarket blocca i programmi, chiedere all'utente.
4. **Raccolte Pokémon senza nome:** ne restano 148 (circa 5.200 carte dubbie). Metodo: cercare una carta tipica nel motore di ricerca limitato a cardmarket.com, leggere il nome del set nell'indirizzo, confermarlo con il numero di carte o il codice stampato, poi scriverlo in `dati/catalogo/espansioni.json`. Le più grandi: 6699, 6700, 6701, 6702, 7009 (Sun & Moon indonesiane/thailandesi, sigle AS), 6549, 6922, 6309, 6335.
5. **Prezzo medio di vendita** (serie `v`): le date passate dei Pokémon si recuperano con `strumenti/importa_archive_org.py` sull'archivio del ramo `storico`, a workflow fermo.
6. **eBay:** account sviluppatore in attesa di approvazione. Poi servono i secret `EBAY_CLIENT_ID` e `EBAY_CLIENT_SECRET`, inseriti dall'utente con `gh secret set`, mai in chat.

Il ramo `storico` contiene i prezzi passati: **non cancellarlo**. Prima di modificarlo, scaricarlo e assicurarsi che il workflow "Aggiorna prezzi" non sia in corso.
