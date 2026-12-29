# Da dove riprendere (aggiornato il 29 dicembre 2026)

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
1. **Yu-Gi-Oh! (29 dicembre 2026):** 81,0% certe, 15,0% probabili, 3.454 da verificare (erano 6.315). Corrette 1.172 rarità probabili che erano sbagliate.
   - **L'ordine degli id NON è sempre l'ordine V.1, V.2.** I set giapponesi inseriti in blocco (quasi tutti tra maggio 2022 e giugno 2023, più 6485) sono "a serpentina": ogni carta comincia dalla rarità con cui è finita la precedente. Nei titoli Cardmarket V.1 è sempre la rarità più bassa, ma può essere l'ultimo id. Mai abbinare un titolo a un id contando la posizione: confrontare anche il prezzo della pagina con il listino.
   - `rarita.versi`: verso di ogni carta. Prove: 36 su 36 sui voti CardTrader dei set a serpentina, 41 giuste e 0 sbagliate (5 lasciate dubbie) contro rarità e prezzo delle pagine Cardmarket, 96% nascondendo il prezzo della carta. Con tre o più prezzi il verso non sbaglia mai (circa 1.200 carte).
   - `rarita.per_posizione`: carte rinominate riconosciute dal posto nel set (21.007 giuste, 0 sbagliate). `rarita.concordi`: seconde stampe (99,8%). `liste_concordi`: edizioni straniere (201 su 201).
   - `ordini.json`: `yugioh` = ordine delle rarità dal basso all'alto, `yugioh_illustrazioni` = set con più illustrazioni ("*" = rarità base, "?" = ignota), `yugioh_blocchi` = set con prima tutte le carte di una rarità.
   - `RICONOSCIUTE` in `catalogo.py`: 6760 Glorious Victors e 6666 Beyond the Brave (OCG).
   - Restano aperti: circa 690 carte in raccolte senza nome né lista (6051, 5787, 6073, 6573, 6052; 4462 è "Misprints", errori di stampa), 500 carte giapponesi assenti dalle liste (5570, 4731, 4714), 730 con più versioni di quelle in lista (6667, 5550, 5891), 820 con verso o ordine non dimostrabile (4689, 4521, 4746), 510 in edizioni straniere non identificate (4630, 6985, 6986).
   - Scartate: V.1 più rara quando il prezzo scende; "una sola rarità in lista vale per tutte le versioni" senza prove nel set (86%).
2. **Rarità mancanti.** Weiss Schwarz (33% certe), World of Warcraft, Star Wars Destiny e Battle Spirits hanno solo TCGplayer, abbinato per nome del set. The Spoils e My Little Pony non hanno fonti. Servirebbe una fonte con l'id Cardmarket.
3. **Link Cardmarket per lingua** (`&language=N`): non verificabile in automatico perché Cardmarket blocca i programmi, chiedere all'utente.
4. **Pokémon chiusi il 28 dicembre 2026:** 95,4% certe e 2% probabili; tra le carte vendute almeno una volta 98,45% certe. Restano 1.992 carte, soprattutto edizioni indonesiane, thailandesi e cinesi senza alcuna fonte per la rarità. Regole provate e scartate perché sbagliano troppo: maggioranza tra ristampe per gli allenatori (75-84%), versioni full art da un solo set (82%). Altre raccolte riconosciute vanno in `dati/catalogo/espansioni.json`.
5. **Prossimi giochi da sistemare:** Dragon Ball (836 dubbie), One Piece (395), Riftbound (148), Magic (2.010).
6. **eBay:** account sviluppatore in attesa di approvazione. Poi servono i secret `EBAY_CLIENT_ID` e `EBAY_CLIENT_SECRET`, inseriti dall'utente con `gh secret set`, mai in chat.

Il ramo `storico` contiene i prezzi passati: **non cancellarlo**. Prima di modificarlo, scaricarlo e assicurarsi che il workflow "Aggiorna prezzi" non sia in corso.
