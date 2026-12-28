# Reel di curiosità

Dal 28/12/2026 il profilo ha un tema solo: «Curiosità dal mondo». Due Reel al giorno, alle 7:39 e alle 18:39 ora di Roma, senza approvazione. Per lingua, tono di Quadro e verifiche valgono anche config/regole-editoriali.md e config/regole-reel.md; dove dicono cose diverse conta questo file. Niente notizie sull'IA.

A ogni uscita si pubblica il Reel già pronto e si prepara il successivo: così ci sono circa 11 ore per rimediare a un problema.

## Scelta della storia
- Una cosa vera che sembra inventata: spazio, natura, animali, luoghi, scienza. Si deve capire e deve colpire già dalle immagini, senza audio.
- Alternare: riprese vere (NASA, NOAA) e animazioni nostre. Mai due storie di fila sullo stesso ambiente. Prima di scegliere guardare `posted.json`.
- Ogni fatto va controllato su due fonti serie (ente di ricerca, università, rivista scientifica) con una ricerca web. Se una cosa non è certa, non si dice.
- Riprese: solo materiale di NASA o NOAA girato da loro, con credito. Niente loghi, persone riconoscibili, scritte in inglese, filmati di terzi ospitati sui loro siti.
- Se nel video non si vede qualcosa che la voce racconta, dirlo nella didascalia.

## Testo e voce
- Sei cartelli, 28-38 secondi. Testo massimo 58 caratteri, battuta di Quadro massimo 38. Il primo cartello dice la cosa incredibile.
- La voce non legge i cartelli: racconta. Frasi corte, italiano parlato, circa 75-85 parole.
- Magnific, modello eleven_v3, voci 55 (Massimo Neri) e 820 (Chiara Conti), alternate. Circa 100 crediti: una generazione sola, salvo errori.
- Didascalia: scena, spiegazione, domanda, credito delle riprese, «La voce è generata con l'IA», fonte.
- `"etichetta_ia": true` sempre, perché la voce è generata (scelta di Matteo del 28/12).

## Passaggi, tutti sul ramo claude/project-thread-107wgb
1. Riprese: `prove-video/ricerche.json` cerca nel catalogo NASA (risultati in `trovati.json`); `prove-video/scarica.json` (nome: pagina o file mp4) scarica in `prove-video/riprese/`. Il push fa partire prova-riprese.yml. Le riprese già usate si tolgono dal repo.
2. `curiosita/AAAA-MM-GG-nome/post.json`: come quello del 28/12. I `secondi` dei cartelli vengono dai tempi delle parole della voce, divisi per `voce_velocita`.
3. Prova locale: `python3 scripts/monta_voce.py curiosita/<cartella> --senza-voce`, poi guardare i fotogrammi.
4. prova-musica.yml con `voce` (link del file di Magnific) e `cartella`: monta e salva in `pronti/<cartella>`.
5. Controllo: fotogrammi del Reel finito, durata, pause della voce ai cambi di cartello, testi, fatti.
6. All'ora di uscita: pubblica-preparato.yml con `cartella` e `fascia`. Una volta sola, dopo aver guardato `posted.json`.

Se il Reel non è a posto non si pubblica: meglio saltare un'uscita.
