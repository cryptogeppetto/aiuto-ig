# AIuto: profilo Instagram @aiuto.ia

Profilo Instagram in italiano con novità sull'intelligenza artificiale, pubblicate in automatico ogni giorno. Tutto gratuito: API Instagram di Meta, GitHub Actions, Claude Code con l'abbonamento personale di Matteo.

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
- .github/workflows/post-giornaliero.yml: pipeline giornaliera.
- README.md: guida all'installazione.

## Cose che funzionano e cose da verificare
- Font Inter incluso in templates/fonts (la versione di Google Fonts non ha la I con grazie e "AIuto" si leggeva "Aluto").
- Verificato in locale: render di copertina, slide, chiusura; conversione video in 4:5; prova a vuoto della pubblicazione.
- Da verificare al primo giro su GitHub: raccolta feed, passo Claude, download di immagine e video dalla fonte, caricamento su Instagram, ramo `media`.
