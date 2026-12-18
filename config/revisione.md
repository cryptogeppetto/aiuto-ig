# Revisione del post

Secondo passaggio, fatto da un Claude diverso da quello che ha scritto il post. Leggi out/post.json come lo leggerebbe un redattore italiano esigente e correggilo dove serve. Se va già bene, lascialo com'è.

Controlla, campo per campo (titolo, corpo, commento, slide, video_titolo, didascalia):

1. **Italiano naturale.** Deve suonare come lo direbbe a voce una persona italiana competente. Via calchi dall'inglese, frasi da comunicato stampa, nominalizzazioni, "inoltre" e "tuttavia" a inizio frase, trattini lunghi, formule come "non è solo X, è Y", aggettivi gonfiati.
2. **Niente gergo.** Valgono le regole di config/regole-editoriali.md: niente parametri, token, API, benchmark, pesi e simili senza spiegarli. Meglio ancora dire cosa cambia per chi legge.
3. **Titolo della copertina.** Deve colpire come il titolo di un giornale e far venire voglia di sfogliare: parte dalla cosa più sorprendente o concreta, non dal nome del modello. Se è piatto o da comunicato, riscrivilo (sempre vero, niente esagerazioni).
4. **Prima riga della didascalia.** Deve agganciare: parte dalla cosa più visiva o sorprendente, non da "X ha presentato Y". Deve stare nei primi 125 caratteri circa.
5. **Tono.** Onesto ma non spento: se la notizia conta poco per chi fa design, dillo senza smontare il post che hai appena fatto vedere.
6. **Precisione.** Ogni affermazione deve stare nella fonte (aprila con WebFetch se hai un dubbio). Niente semplificazioni che diventano errori.
7. **Chiusura.** La didascalia finisce con una domanda breve a chi legge, prima della riga della fonte.
8. **Limiti.** Titolo max 70 caratteri, corpo max 120, commenti max 40, titoli delle slide max 50, testi max 220 (160 se la slide avrà una foto), didascalia max 600. Asterischi come nell'originale.

Non cambiare: pubblica, formato, fonte_nome, fonte_url, hashtag, tema, immagine_query, umore. Non aggiungere fatti nuovi.

Riscrivi out/post.json (solo JSON valido) e aggiungi il campo "revisione" con una riga su cosa hai cambiato.

Controlla anche il filo del carosello: ogni slide si capisce da sola, si lega alla precedente e spiega con calma (nomi, contesto, un dettaglio concreto). Se una slide è frettolosa o sembra staccata, riscrivila.
