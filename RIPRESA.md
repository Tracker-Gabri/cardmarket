# Da dove riprendere (aggiornato il 28 dicembre 2026)

Sito: https://tracker-gabri.github.io/cardmarket/ (pubblicato dal ramo `main`). Il lavoro in corso sta nel ramo `lavori-in-corso`.

## Richieste dell'utente
- Caricare sempre su GitHub ogni modifica. Rispondere in italiano. Il sito si usa da più dispositivi e lo vedranno anche amici.
- **Rarità e versioni precise.** Se un dato è dubbio, scrivere "da verificare" con le possibilità, mai una rarità forse sbagliata.
- **Grafico:** punti uniti, nomi dei siti sopra il grafico da toccare per mostrarli o toglierli, non tutti insieme all'apertura.
- Tutte le carte di tutti i giochi, rarità corrette e prezzi in tutte le lingue, come su Cardmarket.

- **Solo sette giochi per ora:** Pokémon, Yu-Gi-Oh!, One Piece, Dragon Ball, Magic, Lorcana, Riftbound (`ATTIVI`). Gli altri 16 sono spenti ma i dati restano; My Little Pony e The Spoils non interessano.

- **Prezzi da rivedere, dopo le rarità:** per ogni carta tre valori, minimo di mercato, tendenza media e massimo. Il listino pubblico Cardmarket non ha il massimo: andrà deciso con quale dato calcolarlo (offerte CardTrader o picco dello storico).

## Fatto
- Tutti i 23 giochi Cardmarket: 454.273 carte, circa 386.000 rarità certe. `scripts/rarita.py`: voto tra CardTrader, Scryfall, TCGplayer, TCGdex e YAML Yugi. `dati/catalogo/verificate.json` contiene le conferme a mano e prevale su tutto.
- Prezzi per lingua (CardTrader) e foil (Cardmarket).
- `scripts/catalogo.py`, `risolvi()`: rarità, versione, numero e prodotto TCGplayer. Il prodotto TCGplayer viene dall'id di CardTrader, non più dai prezzi.
- `scripts/prezzi.py`: nelle schede CardTrader con più id Cardmarket le offerte giapponesi e inglesi sono separate.
- Storico TCGplayer settimanale da febbraio 2024 (`scripts/tcgplayer.py`, finitura fissa per prodotto) e listini Cardmarket da Internet Archive, nel ramo `storico`.

## Da fare
1. **Yu-Gi-Oh! (28 dicembre 2026):** 80,7% certe, 12,2% probabili, 6.315 da verificare. Le versioni si riconoscono dall'ordine degli id nel set:
   - `dati/catalogo/ordini.json`: ordine delle rarità set per set, letto nei titoli Cardmarket trovati con il motore di ricerca (primo controllo su 65 titoli: 46 giusti, 1 sbagliato e poi corretto nel set 4694, 16 ancora da verificare, 2 non trovati; controllo finale su 30 titoli, in parte gli stessi: 29 giusti, 1 da verificare). Attenzione: anni vicini possono avere ordini diversi (Chaos Impact: V.3 Ultimate; Dark Neostorm: V.4 Ultimate). Non generalizzare senza un titolo.
   - `rarita.ordine_nel_set` (prezzi del set, 99,3%), `ordine_per_convenzione` (coppie confermate in almeno 8 set), `blocchi` (99,9%).
   - Scartate: V.1 più rara quando il prezzo scende (92,6%), quattro versioni in ordine di elenco.
   - Set ancora aperti: 6061 Quarter Century Art Collection e 4539 Prismatic Art Collection (più illustrazioni), 6051, 6666, 5787, 6760 (senza nome), 4583 Rising Rampage, 4620 Cybernetic Horizon, 4592.
2. **Rarità mancanti.** Weiss Schwarz (33% certe), World of Warcraft, Star Wars Destiny e Battle Spirits hanno solo TCGplayer, abbinato per nome del set. The Spoils e My Little Pony non hanno fonti. Servirebbe una fonte con l'id Cardmarket.
3. **Link Cardmarket per lingua** (`&language=N`): non verificabile in automatico perché Cardmarket blocca i programmi, chiedere all'utente.
4. **Pokémon chiusi il 28 dicembre 2026:** 95,4% certe e 2% probabili; tra le carte vendute almeno una volta 98,45% certe. Restano 1.992 carte, soprattutto edizioni indonesiane, thailandesi e cinesi senza alcuna fonte per la rarità. Regole provate e scartate perché sbagliano troppo: maggioranza tra ristampe per gli allenatori (75-84%), versioni full art da un solo set (82%). Altre raccolte riconosciute vanno in `dati/catalogo/espansioni.json`.
5. **Prossimi giochi da sistemare:** Dragon Ball (836 dubbie), One Piece (395), Riftbound (148), Magic (2.010).
6. **eBay:** account sviluppatore in attesa di approvazione. Poi servono i secret `EBAY_CLIENT_ID` e `EBAY_CLIENT_SECRET`, inseriti dall'utente con `gh secret set`, mai in chat.

Il ramo `storico` contiene i prezzi passati: **non cancellarlo**. Prima di modificarlo, scaricarlo e assicurarsi che il workflow "Aggiorna prezzi" non sia in corso.
