# Profilo Instagram sulle novità AI

Ogni mattina il sistema legge le fonti, sceglie una notizia, la verifica, scrive testo e didascalia, genera un'immagine in formato 4:5 (1080x1350) e la pubblica su Instagram. Tutto gira gratis su GitHub; i testi li scrive Claude con il tuo abbonamento.

## Caroselli

Di norma ogni post è un **carosello**: copertina con foto e fumetto della mascotte, da 2 a 6 slide interne (una idea ciascuna, su fondo nero o beige alternati), slide di chiusura con la fonte e @aiuto.ia. Se la pagina ufficiale della notizia ha un video scaricabile, entra come seconda slide: viene adattato a 4:5 senza tagli (video intero al centro, sfondo sfocato) e accorciato a 30 secondi. I video incorporati da YouTube o simili non vengono presi. Per le notizie con un solo punto Claude può fare un'immagine singola.

I file del giorno vengono messi su un ramo `media` del repository, riscritto a ogni pubblicazione: Instagram li scarica da lì e la cronologia non si gonfia. Il repository deve essere pubblico.

## Le immagini

Ogni post ha una **foto a tutta pagina**, a colori, con una sfumatura nera nella parte bassa che la scurisce dove sta il testo. Sopra la foto: titolo su blocchi pieni con le parole chiave evidenziate, logotipo AIuto, fonte e un unico riquadro in cui la mascotte dice la notizia e chiude con un commento brevissimo.

Da dove arriva la foto, in ordine:
1. **L'immagine di copertina della notizia**, presa dalla pagina ufficiale della fonte (Anthropic, OpenAI, Google, DeepMind, Meta, Mistral, Hugging Face). Sono immagini che le aziende pubblicano per la stampa e che riguardano proprio l'annuncio. Il credito ("Immagine: OpenAI News") finisce in didascalia. Vale solo per i domini dei feed in `config/fonti.json`: niente immagini da testate terze, agenzie o aggregatori come Hacker News.
2. **Pexels** (gratuito, licenza libera), se la pagina non ha un'immagine usabile. Serve una chiave API gratuita da pexels.com/api.
3. **Libreria propria** in `immagini-libreria/<tema>/` (modello, strumento, ricerca, norme, immagini, video, codice, audio, generico), per esempio con immagini generate da te su Magnific.
4. **Pattern di quadrati** nei colori del brand, se non c'è nessuna foto. Il post esce comunque.

Un avvertimento sui diritti: "scopo redazionale" non li copre da solo. Le immagini dei press kit sono pensate per la stampa, ma restano di chi le ha fatte, e Instagram può rimuovere un post su segnalazione. Per questo il credito è sempre in didascalia e le immagini vengono prese solo dai siti ufficiali. Evita le foto di persone reali (dirigenti, ricercatori): se compaiono nella copertina, meglio la foto di riserva.

## Il personaggio

Il profilo si chiama **AIuto** (logotipo con "AI" in un quadrato arancione) e ha una mascotte: un quadrato con due occhi che commenta ogni notizia con una battuta asciutta. È disegnato in codice (`scripts/render.py`), quindi è identico in ogni post e non costa nulla. Ha sette espressioni (neutro, sorpreso, scettico, pensieroso, contento, in panico, sollevato) e Claude sceglie quella giusta per la notizia. Tono e limiti dell'ironia sono in `config/regole-editoriali.md`.

## Cosa c'è dentro

| Cartella o file | A cosa serve |
|---|---|
| `config/brand.json` | nome, handle e colori del profilo (provvisori) |
| `config/fonti.json` | i feed da cui prende le notizie |
| `config/regole-editoriali.md` | tono, criteri di scelta, verifica, cosa non fare |
| `templates/post.html` | il template quadrato dell'immagine (foto, titolo, mascotte) |
| `immagini-libreria/` | foto proprie per tema, usate se Pexels non risponde |
| `scripts/` | raccolta notizie, generazione immagine, pubblicazione |
| `.github/workflows/reel-giornaliero.yml` | i due Reel al giorno, mattina e sera: sceglie la storia, monta, controlla e pubblica da solo |
| `.github/workflows/post-giornaliero.yml` | prepara un carosello, solo quando lo si lancia a mano |
| `posted.json` | registro dei post usciti (si crea da solo) |

## Impostazione, una volta sola

### 1. Account Instagram (fatto il 17/12/2026)
@aiuto.ia è un account **Creator** collegato alla pagina Facebook **AIuto**.

### 2. App Meta (fatto il 17/12/2026)
App "AIuto pubblicazione", caso d'uso Instagram con **Facebook Login**. Permessi: `instagram_basic`, `instagram_content_publish`, `pages_show_list`, `pages_read_engagement`, `business_management`, limitati alla pagina AIuto e a @aiuto.ia.

- Token: si genera nel Graph API Explorer con quei permessi, poi si allunga a 60 giorni con "Estendi token d'accesso" nel debugger dei token.
- ID dell'account Instagram: `GET /me/accounts?fields=instagram_business_account`.
- Lo script usa `https://graph.facebook.com/v27.0`; per cambiare host o versione imposta la variabile `IG_GRAPH`.
- Le immagini vengono salvate in JPEG, perché l'API di Instagram non accetta i PNG.

### 3. Repository GitHub
1. Crea un repository **pubblico** (serve perché Instagram deve poter scaricare l'immagine) e carica questa cartella.
2. In *Settings > Secrets and variables > Actions* aggiungi i secrets:
   - `IG_USER_ID`
   - `IG_ACCESS_TOKEN`
   - `CLAUDE_CODE_OAUTH_TOKEN`: lo ottieni dal terminale con `claude setup-token`, con il tuo abbonamento
   - `PEXELS_API_KEY` (facoltativo ma consigliato): chiave gratuita da pexels.com/api
3. Nella scheda *Variables* aggiungi `PUBLISH_MODE`. Lasciala **vuota** all'inizio.

### 4. Prima prova
Vai in *Actions > Post giornaliero > Run workflow*. Con `PUBLISH_MODE` vuota non pubblica niente: stampa nel log la didascalia che sarebbe uscita e salva in `out/` il file `post.json` e l'immagine (scheda *Artifacts*). Controlla i risultati per qualche giorno.

### 5. Accensione
Quando il risultato ti convince, imposta `PUBLISH_MODE` = `auto`. Da lì pubblica da solo, al massimo 2 post al giorno (si cambia con la variabile `MAX_POST_AL_GIORNO`).

## Controlli di sicurezza

- **Interruttore di emergenza:** per fermare i Reel disattiva *Reel giornaliero* in *Actions* (tre puntini, *Disable workflow*). Per i caroselli svuota `PUBLISH_MODE`.
- **Nessuna notizia buona:** se Claude non trova nulla che regga la verifica, non pubblica.
- **Doppioni:** non ripropone notizie già uscite (registro `posted.json`).
- **Limite giornaliero** nello script di pubblicazione.

## Da tenere d'occhio

- Il token di Instagram scade ogni 60 giorni: va rinnovato (si può automatizzare in un secondo momento).
- Prima di fidarti dell'uso di Claude Code in automatico con il tuo abbonamento, controlla le condizioni del tuo piano e quanto consuma al giorno.
- I feed cambiano indirizzo ogni tanto: se un feed non risponde, viene saltato e lo vedi nel log.
- Le regole editoriali riducono gli errori, non li eliminano. Nelle prime settimane rileggi i post.

## Per cambiare il taglio del profilo

Modifica `config/regole-editoriali.md` (chi legge, cosa scegliere) e `config/fonti.json`. Non serve toccare il codice.
