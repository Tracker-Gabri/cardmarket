# Da dove riprendere (aggiornato il 28 dicembre 2026)

Sito: https://tracker-gabri.github.io/cardmarket/ (pubblicato dal ramo `main`). Il lavoro in corso sta nel ramo `lavori-in-corso`.

## Richieste dell'utente
- Caricare sempre su GitHub ogni modifica. Rispondere in italiano. Il sito si usa da più dispositivi e lo vedranno anche amici.
- **Rarità e versioni precise.** Se un dato è dubbio, scrivere "da verificare" con le possibilità, mai una rarità forse sbagliata.
- **Grafico:** punti uniti, nomi dei siti sopra il grafico da toccare per mostrarli o toglierli, non tutti insieme all'apertura.
- **Prossimo passo:** tutte le carte di tutti i giochi, rarità corrette e prezzi in tutte le lingue, come su Cardmarket.

## Fatto
- `scripts/rarita.py`: voto tra CardTrader, TCGplayer, TCGdex e YAML Yugi. 157.427 rarità certe su 192.269. `dati/catalogo/verificate.json` contiene le conferme a mano e prevale su tutto.
- `scripts/catalogo.py`, `risolvi()`: rarità, versione, numero e prodotto TCGplayer. Il prodotto TCGplayer viene dall'id di CardTrader, non più dai prezzi.
- `scripts/prezzi.py`: nelle schede CardTrader con più id Cardmarket le offerte giapponesi e inglesi sono separate.
- Storico TCGplayer settimanale da febbraio 2024 (`scripts/tcgplayer.py`, finitura fissa per prodotto) e listini Cardmarket da Internet Archive, nel ramo `storico`.

## Da fare
1. **Exodia DL2-089** (id 732689 e 732690): esistono Ultra Rare e Ultra Parallel Rare, ma nessuna fonte dice quale id sia quale. CardTrader non ha le serie Duelist Legacy e Cardmarket blocca la lettura automatica. L'utente può guardare le due schede; poi scriverlo in `verificate.json`.
2. **Altri giochi.** I listini pubblici Cardmarket hanno 23 giochi (id 1-25 tranne 4 e 14), circa 464.000 carte. CardTrader ne copre 16 con id Cardmarket e rarità (`python scripts/dettagli.py prova` li elenca). Per Magic c'è anche Scryfall, che dichiara `cardmarket_id`. La pagina deve caricare un gioco per volta.
3. **Lingue.** Cardmarket non pubblica prezzi per lingua. Le offerte CardTrader hanno la proprietà `*_language`: si può salvare il minimo per lingua.
4. **eBay:** account sviluppatore in attesa di approvazione. Poi servono i secret `EBAY_CLIENT_ID` e `EBAY_CLIENT_SECRET`, inseriti dall'utente con `gh secret set`, mai in chat.

Il ramo `storico` contiene i prezzi passati: **non cancellarlo**. Prima di modificarlo, scaricarlo e assicurarsi che il workflow "Aggiorna prezzi" non sia in corso.
