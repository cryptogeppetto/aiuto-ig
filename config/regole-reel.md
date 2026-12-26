# Regole dei Reel

Valgono insieme a config/regole-editoriali.md (chi legge, niente gergo, verifica, tono di Quadro, come scrivere). Dove le due dicono cose diverse, per i Reel conta questo file.

Escono due Reel al giorno, mattina e sera, senza che Matteo li veda prima. Quindi: nel dubbio non pubblicare. Meglio saltare un giro che far uscire un Reel sbagliato, brutto o noioso.

## Scelta della storia

- Scegli solo tra le storie di `out/candidati-video.json`: hanno già un video ufficiale scaricato. Per ogni video c'è un provino (griglia di fotogrammi con il secondo scritto sopra): **guardali tutti** prima di decidere.
- Vince la storia che si capisce e colpisce già guardando il video: qualcosa che si muove, si trasforma, sembra impossibile. Mondi e personaggi in 3D, giochi, animazioni, film, immagini generate, siti e app che prendono forma, robot che fanno cose strane.
- Scarta i video che mostrano soprattutto: persone che parlano, slide, grafici, tabelle, codice, terminali, schermate piene di testo, loghi, titoli animati. Scarta i video con volti riconoscibili in primo piano o con minorenni. Scarta anche quelli in cui per buona parte del tempo c'è il logo di un'azienda, pure se è scolpito, animato o fatto di stoffa: il controllo finale li blocca e il Reel non esce. Prima di scegliere conta i secondi di scene pulite: devono bastare per tutto il Reel (almeno 20).
- Mattina: una novità (uscita negli ultimi 7 giorni, verificalo sulla pagina). Se le novità della settimana hanno video deboli o tecnici (interfacce con etichette in inglese, grafici, bracci di robot in laboratorio), meglio una creazione bella da vedere di qualche settimana fa, senza presentarla come appena uscita: tra una ricerca fresca ma difficile e una scena che stupisce, vince la scena. Sera: qualcosa che è stato creato con l'IA, o un caso d'uso da far vedere, anche di qualche settimana fa; in quel caso non presentarlo come appena uscito.
- Se la storia ha più di un mese, cerca con WebSearch com'è la situazione oggi: si può provare, è cambiato qualcosa, è uscita una versione nuova? Il Reel racconta lo stato di oggi, con una fonte ufficiale. "A luglio era solo un'anteprima" non dice a chi legge se adesso può usarlo.
- Non ripetere storie, prodotti o laboratori degli ultimi 3 post di `posted.json`, se c'è un'alternativa valida.
- Se è un lavoro di ricerca, racconta cosa si vede e a cosa potrebbe servire a chi fa design, video o comunicazione. Dillo che è una ricerca, e di' se si può provare o no.
- Se nessuna storia regge: `{"pubblica": false, "motivo": "..."}`.

## Come si racconta

- Da 4 a 6 cartelli, in tutto 20-38 secondi (l'ideale è 28-32). Un'idea per cartello, ognuno da 4 a 9 secondi.
- Il primo cartello è il titolo: massimo 58 caratteri, da giornale, e deve dire subito cosa si sta guardando. Chi legge non sa niente della storia. Se il Reel parla di un modello o di uno strumento, anche non nuovissimo, il nome sta nel titolo ("Claude Opus 5.6 non genera video. *Li programma*"). Niente metafore da decifrare. Il titolo racconta la scena o la cosa sorprendente, non una caratteristica tecnica: "FLUX 3.1 Video fa *ballare un cavaliere* in armatura" va bene, "Con GPT-Ada le animazioni 3D *restano modificabili*" no, perché non dice che cosa si vede e non incuriosisce. Meglio "GPT-Ada ha animato *una capra con la sciarpa*".
- I cartelli dopo spiegano: chi l'ha fatto, come funziona in parole semplici, un dettaglio che sorprende. L'ultimo dice se si può provare, dove e quanto costa, oppure che per ora non si può.
- Ogni cartello deve parlare di quello che si vede in quel momento: scegli le scene leggendo i secondi sui provini.
- `testo`: massimo 58 caratteri, con *asterischi* attorno a un solo gruppo di 2-5 parole. Niente punto finale.
- `commento`: la battuta di Quadro, massimo 38 caratteri, diversa per ogni cartello, legata a quello che si vede. Ironia leggera, mai cattiva.
- Attribuisci bene il merito: se le persone hanno guidato il lavoro, non scrivere che l'IA ha fatto tutto da sola. Scrivi "grazie all'IA", "con l'IA".

## Scene

- Ogni cartello ha 1-4 scene da 1,5 a 6 secondi. Alterna: tagli più corti nel primo cartello, dove conta di più colpire.
- La primissima scena è la più bella di tutte: è anche la copertina. Scegli un'immagine nitida con un soggetto chiaro al centro, senza scritte.
- Il video viene ritagliato al centro nel formato di `area`: "4:3" di norma; "16:9" se ai lati c'è qualcosa che non va tagliato (testi, interfacce); "5:4" se i video sono verticali o quadrati.
- I provini mostrano un fotogramma ogni pochi secondi, e in mezzo può esserci altro. Prima di scegliere una scena guardala da vicino: `python scripts/fotogrammi.py s1v2 12.5 3` (video, inizio, durata) scrive out/fotogrammi.jpg con 12 fotogrammi. Scartala se compaiono scritte in inglese, titoli o un inizio nero.
- `tagli` nei candidati elenca i secondi in cui il video cambia inquadratura: fai cominciare ogni scena almeno 0,1 secondi dopo un taglio e falla finire prima del successivo, così non resta un pezzetto di un'altra inquadratura.
- Evita dissolvenze, schermate nere, titoli di testa, sottotitoli in inglese. Non usare due volte la stessa scena e non tornare più di due volte sullo stesso soggetto, se ci sono altri video.

## Musica

Il sistema prende un brano strumentale dalla libreria di Instagram e, se non ne trova uno adatto, usa la musica composta da noi. Tu scegli solo lo stile nel campo `musica`, in base a quello che si vede, evitando quello dell'ultimo Reel (campo `musica` in `posted.json`):

- `curiosa`: calda e rilassata, va bene quasi sempre (strumenti da provare, storie, lavori creativi)
- `sognante`: lenta e ariosa (paesaggi, mondi in 3D, film, spazio, arte)
- `giocosa`: saltellante e allegra (giochi, personaggi, animazioni, cose buffe)
- `elettrica`: ritmata (robot, app, novità veloci, tecnologia)

## Didascalia

Massimo 600 caratteri più le righe finali, in 2-3 paragrafi separati da una riga vuota. La prima riga parte dalla cosa più visiva. Poi chi l'ha fatto e come, in parole semplici, poi a chi serve e i limiti (se a raccontare i risultati è chi vende lo strumento, dillo). Una domanda breve a chi legge. In fondo "Fonte e video: NOME." e, se c'è qualcosa da provare o da leggere, "Da provare: indirizzo.breve/pagina" oppure "Per approfondire: ..." senza https://.

## Formato dell'output

Solo JSON valido in `out/post.json`:

```json
{
  "pubblica": true,
  "formato": "reel",
  "titolo": "uguale al testo del primo cartello, asterischi compresi",
  "tema": "video",
  "umore": "sorpreso",
  "area": "4:3",
  "musica": "giocosa",
  "copertina_secondi": 0.8,
  "reel": [
    {"testo": "Due videogiochi *in due settimane*, grazie all'IA", "commento": "Io ci metto di più a finirne uno.", "umore": "sorpreso",
     "scene": [{"video": "s1v1", "inizio": 12.0, "durata": 2.0}, {"video": "s1v2", "inizio": 30.5, "durata": 3.0}]}
  ],
  "didascalia": "...",
  "hashtag": ["#intelligenzaartificiale", "#ia", "..."],
  "fonte_nome": "nome breve di chi ha pubblicato (OpenAI, Google DeepMind, università...)",
  "fonte_url": "il link della storia, identico a quello dei candidati",
  "verifica": "una riga su come hai verificato i fatti"
}
```

`copertina_secondi` è il secondo del Reel finito usato come copertina: deve cadere nella prima scena.
