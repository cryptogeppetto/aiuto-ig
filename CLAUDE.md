# AIuto: profilo Instagram @aiuto.ia

Profilo Instagram in italiano: dal 28/12/2026 solo «Curiosità dal mondo» (prima novità sull'IA), due Reel al giorno. Come si preparano: config/regole-curiosita.md. Tutto gratuito: API Instagram di Meta, GitHub Actions, Claude Code con l'abbonamento personale di Matteo. Unica spesa: la voce di Magnific, con i crediti di Matteo.

## Regole di lavoro
- Italiano naturale, da persona vera: niente calchi dall'inglese, niente tic da testo generato. Vale per testi dei post, README e risposte.
- I prompt scritti per Matteo vanno in un blocco di codice.
- Stile grafico: layout minimal con forme regolari, soprattutto il quadrato. Nero, beige, arancio, font Inter, formato 4:5 (1080x1350). Non cambiare il look senza chiederlo.
- Foto sempre a colori (mai virate) con sfumatura nera in basso. Mai foto di persone reali identificabili, minorenni, loghi altrui.
- Immagini e video solo dalla pagina ufficiale della fonte (domini dei feed in config/fonti.json), sempre con il credito in didascalia.
- Prima di pubblicare davvero: prova a vuoto per qualche giorno (PUBLISH_MODE vuota).

## Dove sta cosa
- config/brand.json: palette, varianti, logotipo, handle. config/regole-editoriali.md: cosa scegliere, come scrivere, formato JSON. config/fonti.json: feed.
- scripts/: fetch_news.py, fetch_image.py, fetch_video.py, render.py (HTML -> JPEG con Playwright), publish.py (API Meta).
- templates/post.html (copertina) e slide.html (slide interne e chiusura).
- .github/workflows/reel-giornaliero.yml (Reel sull'IA, fermo dal 28/12/2026): due Reel al giorno (mattina e sera), pubblicati senza approvazione per scelta di Matteo del 22/12/2026. Passi: trova_video.py (storie con video ufficiale scaricabile e provini), scelta di Claude (config/regole-reel.md), monta_scene.py, reel.py (suoni di Quadro e musica nostra di riserva: musica.py), controllo finale (config/controllo-reel.md), musica_ig.py (brano strumentale dalla libreria di Instagram), publish.py. Il risultato finisce sul ramo prove-reel. viste.json tiene le storie già proposte, che passano in fondo; se nel primo gruppo di 10 nessuna regge si guarda una volta il gruppo di riserva. Con l'input prova=true non pubblica.
- .github/workflows/post-giornaliero.yml: caroselli, solo a mano. .github/workflows/pubblica-preparato.yml: pubblica una cartella del ramo preparati.
- README.md: guida all'installazione.

## Cose che funzionano e cose da verificare
- Font Inter incluso in templates/fonts (la versione di Google Fonts non ha la I con grazie e "AIuto" si leggeva "Aluto").
- Verificato in locale: render di copertina, slide, chiusura; conversione video in 4:5; prova a vuoto della pubblicazione.
- Da verificare al primo giro su GitHub: raccolta feed, passo Claude, download di immagine e video dalla fonte, caricamento su Instagram, ramo `media`.
