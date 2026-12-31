#!/usr/bin/env python3
"""Pubblica su Instagram un'immagine singola o un carosello (immagini e video), con la didascalia di out/post.json,
tramite l'API ufficiale di Meta. L'elenco dei file e il loro ordine sono in out/media.json.

Variabili d'ambiente:
  IG_USER_ID         id dell'account Instagram professionale
  IG_ACCESS_TOKEN    token di lunga durata
  IG_GRAPH           facoltativo, host dell'API (default graph.facebook.com)
  MEDIA_BASE_URL     indirizzo pubblico della cartella con i file (lo imposta il workflow)
  PUBLISH_MODE       "auto" per pubblicare davvero, qualsiasi altro valore = prova a vuoto
  MAX_POST_AL_GIORNO limite di sicurezza (default 2)
  FASCIA             facoltativo, "mattina" o "sera": finisce in posted.json, così il giro dei Reel sa se ha già pubblicato
"""
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# Login Facebook (pagina collegata): graph.facebook.com. Con il login Instagram: IG_GRAPH=https://graph.instagram.com/v27.0
GRAPH = os.environ.get("IG_GRAPH", "https://graph.facebook.com/v27.0").rstrip("/")
VOLUME_BRANO = 60   # da 1 a 100: volume del brano di Instagram rispetto ai suoni di Quadro


def chiama(url, dati=None):
    corpo = urllib.parse.urlencode(dati).encode() if dati else None
    req = urllib.request.Request(url, data=corpo, method="POST" if dati else "GET")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        sys.exit(f"Errore Meta {e.code}: {e.read().decode()[:500]}")


def main():
    post = json.loads((ROOT / "out" / "post.json").read_text(encoding="utf-8"))
    if not post.get("pubblica"):
        print("Nessun post da pubblicare oggi:", post.get("motivo", ""))
        return

    registro_path = ROOT / "posted.json"
    registro = json.loads(registro_path.read_text(encoding="utf-8")) if registro_path.exists() else []
    oggi = date.today().isoformat()
    limite = int(os.environ.get("MAX_POST_AL_GIORNO", "2"))
    # il post fisso non conta nel limite: è un post del profilo, non una notizia
    gia_oggi = sum(1 for p in registro if p["data"] == oggi and p.get("fonte_url") != "post-fisso")

    didascalia = post["didascalia"].strip() + "\n\n" + " ".join(post["hashtag"])
    if len(didascalia) > 2000:
        sys.exit("Didascalia troppo lunga.")

    if os.environ.get("PUBLISH_MODE") != "auto":
        print("PROVA A VUOTO (PUBLISH_MODE != auto). Non pubblico. Didascalia che sarebbe uscita:\n")
        print(didascalia)
        m = json.loads((ROOT / "out" / "media.json").read_text(encoding="utf-8"))
        print("\nContenuti:", ", ".join(f"{x['file']} ({x['tipo']})" for x in m))
        return

    if gia_oggi >= limite:
        sys.exit("Limite giornaliero raggiunto: non pubblico.")

    media = json.loads((ROOT / "out" / "media.json").read_text(encoding="utf-8"))
    base = os.environ["MEDIA_BASE_URL"].rstrip("/")
    uid, token = os.environ["IG_USER_ID"], os.environ["IG_ACCESS_TOKEN"]

    def attendi(cid, tentativi):
        for _ in range(tentativi):
            stato = chiama(f"{GRAPH}/{cid}?fields=status_code&access_token={token}")
            if stato.get("status_code") == "FINISHED":
                return
            if stato.get("status_code") == "ERROR":
                sys.exit(f"Instagram ha rifiutato il contenuto {cid}.")
            time.sleep(5)
        sys.exit("Instagram non ha finito di elaborare il contenuto.")

    if media[0]["tipo"] == "reel":
        # Reel: un solo video verticale, condiviso anche nella griglia del profilo
        m = media[0]
        dati = {"media_type": "REELS", "caption": didascalia, "share_to_feed": "true", "access_token": token,
                **({"is_ai_generated": "true"} if post.get("etichetta_ia") else {}),
                **({"cover_url": f"{base}/{m['copertina']}"} if m.get("copertina") else {"thumb_offset": "1500"})}
        cid = None
        if post.get("brano") and m.get("file_effetti"):
            # brano della libreria di Instagram sopra i suoni di Quadro; se Meta lo rifiuta si torna alla nostra musica
            audio = {"audio_id": post["brano"]["id"], "audio_volume": VOLUME_BRANO, "video_volume": 100}
            try:
                cid = chiama(f"{GRAPH}/{uid}/media", {**dati, "video_url": f"{base}/{m['file_effetti']}", "audio_configuration": json.dumps(audio)})["id"]
                attendi(cid, 90)
                print("Musica: ", post["brano"]["titolo"], "di", post["brano"]["artista"])
            except SystemExit as exc:
                print(f"Brano non utilizzabile ({exc}): uso la nostra musica.")
                cid = None
                post.pop("brano")
        if cid is None:
            cid = chiama(f"{GRAPH}/{uid}/media", {**dati, "video_url": f"{base}/{m['file']}"})["id"]
            attendi(cid, 90)
    elif len(media) == 1:
        contenitore = chiama(f"{GRAPH}/{uid}/media", {"image_url": f"{base}/{media[0]['file']}", "caption": didascalia, "access_token": token})
        cid = contenitore["id"]
        attendi(cid, 12)
    else:
        figli = []
        for m in media:
            dati = {"is_carousel_item": "true", "access_token": token}
            if m["tipo"] == "video":
                dati.update({"media_type": "VIDEO", "video_url": f"{base}/{m['file']}"})
            else:
                dati["image_url"] = f"{base}/{m['file']}"
            fid = chiama(f"{GRAPH}/{uid}/media", dati)["id"]
            attendi(fid, 60 if m["tipo"] == "video" else 12)
            figli.append(fid)
        cid = chiama(f"{GRAPH}/{uid}/media", {"media_type": "CAROUSEL", "children": ",".join(figli), "caption": didascalia, "access_token": token})["id"]
        attendi(cid, 24)
    try:
        risultato = chiama(f"{GRAPH}/{uid}/media_publish", {"creation_id": cid, "access_token": token})
    except SystemExit as exc:
        # il 31/12/2026 Meta ha risposto 500 ma il Reel era uscito: prima di dare errore si guarda il profilo
        print(f"{exc}\nControllo se il post è uscito lo stesso.")
        time.sleep(30)
        ultimi = chiama(f"{GRAPH}/{uid}/media?fields=id,caption&limit=3&access_token={token}").get("data", [])
        risultato = next((u for u in ultimi if (u.get("caption") or "").strip()[:150] == didascalia[:150]), None)
        if not risultato:
            raise

    registro.append({"data": oggi, "titolo": post["titolo"], "fonte_url": post["fonte_url"], "ig_media_id": risultato["id"], "elementi": len(media),
                     **({"fascia": os.environ["FASCIA"]} if os.environ.get("FASCIA") else {}),
                     **({"musica": post["musica"]} if post.get("musica") else {}),
                     **({"brano": post["brano"]} if post.get("brano") else {}),
                     "emoji": bool(re.search("[\U0001F300-\U0001FAFF\u2600-\u27BF]", didascalia))})
    registro_path.write_text(json.dumps(registro, ensure_ascii=False, indent=2), encoding="utf-8")
    print("Pubblicato, id:", risultato["id"])


if __name__ == "__main__":
    main()
