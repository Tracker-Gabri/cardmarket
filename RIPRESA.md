# Da dove riprendere (aggiornato il 28 dicembre 2026)

Sito: https://tracker-gabri.github.io/cardmarket/ (pubblicato dal ramo `main`). Il lavoro in corso sta nel ramo `lavori-in-corso`.

## Richieste dell'utente
- Caricare sempre su GitHub ogni modifica. Rispondere in italiano. Il sito si usa da più dispositivi e lo vedranno anche amici.
- **Rarità e versioni precise.** Se un dato è dubbio, scrivere "da verificare" con le possibilità, mai una rarità forse sbagliata.
- **Grafico:** punti uniti, nomi dei siti sopra il grafico da toccare per mostrarli o toglierli, non tutti insieme all'apertura.
- Tutte le carte di tutti i giochi, rarità corrette e prezzi in tutte le lingue, come su Cardmarket.

## Fatto
- Tutti i 23 giochi Cardmarket: 454.273 carte, circa 386.000 rarità certe. `scripts/rarita.py`: voto tra CardTrader, Scryfall, TCGplayer, TCGdex e YAML Yugi. `dati/catalogo/verificate.json` contiene le conferme a mano e prevale su tutto.
- Prezzi per lingua (CardTrader) e foil (Cardmarket).
- `scripts/catalogo.py`, `risolvi()`: rarità, versione, numero e prodotto TCGplayer. Il prodotto TCGplayer viene dall'id di CardTrader, non più dai prezzi.
- `scripts/prezzi.py`: nelle schede CardTrader con più id Cardmarket le offerte giapponesi e inglesi sono separate.
- Storico TCGplayer settimanale da febbraio 2024 (`scripts/tcgplayer.py`, finitura fissa per prodotto) e listini Cardmarket da Internet Archive, nel ramo `storico`.

## Da fare
1. **Altre carte Duelist Legacy con due versioni** (per esempio DL2-001 e DL2-005): stesso dubbio tra Ultra Rare e Ultra Parallel Rare di Exodia DL2-089, che l'utente ha controllato su Cardmarket (V.1 Ultra Rare, V.2 Ultra Parallel Rare) ed è in `verificate.json`. Non estendere la conferma alle altre senza una prova.
2. **Rarità mancanti.** Weiss Schwarz (33% certe), World of Warcraft, Star Wars Destiny e Battle Spirits hanno solo TCGplayer, abbinato per nome del set. The Spoils e My Little Pony non hanno fonti. Servirebbe una fonte con l'id Cardmarket.
3. **Link Cardmarket per lingua** (`&language=N`): non verificabile in automatico perché Cardmarket blocca i programmi, chiedere all'utente.
4. **eBay:** account sviluppatore in attesa di approvazione. Poi servono i secret `EBAY_CLIENT_ID` e `EBAY_CLIENT_SECRET`, inseriti dall'utente con `gh secret set`, mai in chat.

Il ramo `storico` contiene i prezzi passati: **non cancellarlo**. Prima di modificarlo, scaricarlo e assicurarsi che il workflow "Aggiorna prezzi" non sia in corso.
