#!/usr/bin/env python3
"""Sceglie un brano dalla libreria musicale di Instagram con l'API ufficiale (Instagram Audio API, solo con login Facebook).
Meta restituisce solo musica autorizzata per la pubblicazione tramite API. Sola lettura: a pubblicare è publish.py.

Variabili d'ambiente: IG_USER_ID, IG_ACCESS_TOKEN, IG_GRAPH (facoltativa).
Uso: python scripts/musica_ig.py --scegli                     brano per out/post.json, in base al campo "musica"
     python scripts/musica_ig.py "lofi instrumental" ""        elenca i risultati (senza parole: i brani di tendenza)"""
import json
import os
import random
import re
import subprocess
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
GRAPH = os.environ.get("IG_GRAPH", "https://graph.facebook.com/v27.0").rstrip("/")
RICERCHE = {
    "curiosa": ["lofi instrumental", "chill instrumental", "jazzy instrumental", "acoustic instrumental", "hip hop instrumental"],
    "sognante": ["ambient cinematic instrumental", "dreamy instrumental", "peaceful piano instrumental", "cinematic instrumental", "ethereal instrumental"],
    "giocosa": ["playful instrumental", "happy instrumental", "funk instrumental", "quirky instrumental", "upbeat instrumental"],
    "elettrica": ["electronic instrumental", "synthwave instrumental", "house instrumental", "techno instrumental", "energetic instrumental"],
}
SENZA_RIPETERE = 20   # un brano non torna prima di tanti Reel


def cerca(parole="", tipo="music"):
    dati = {"audio_type": tipo, "user_id": os.environ["IG_USER_ID"], "access_token": os.environ["IG_ACCESS_TOKEN"]}
    if parole:
        dati["search_query"] = parole
    try:
        with urllib.request.urlopen(f"{GRAPH}/ig_audio?{urllib.parse.urlencode(dati)}", timeout=40) as r:
            risposta = json.loads(r.read())
    except urllib.error.HTTPError as e:
        # si riporta solo il messaggio di Meta, mai l'indirizzo (contiene il token)
        raise RuntimeError(f"Meta {e.code}: {e.read().decode('utf-8', 'replace')[:400]}") from None
    return risposta.get("audio") or risposta.get("data") or []


def parte_subito(url):
    """Il Reel usa l'inizio del brano: si scartano quelli che cominciano quasi in silenzio. Restituisce la differenza in dB."""
    with tempfile.TemporaryDirectory() as d:
        file = Path(d) / "brano"
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=40) as r:
            file.write_bytes(r.read(30_000_000))
        grezzo = subprocess.run(["ffmpeg", "-v", "error", "-t", "35", "-i", str(file), "-ac", "1", "-ar", "16000", "-f", "f32le", "-"],
                                capture_output=True, check=True, timeout=60).stdout
    x = np.frombuffer(grezzo, np.float32)
    if len(x) < 16000 * 20:
        return -99.0
    forza = lambda y: 20 * np.log10(np.sqrt(np.mean(y ** 2)) + 1e-6)  # noqa: E731
    differenza = forza(x[: 16000 * 3]) - forza(x)
    return round(float(differenza), 1)


def scegli(stile, seme, usati):
    brani, visti = [], set()
    for parole in RICERCHE[stile]:
        try:
            for b in cerca(parole):
                if b.get("audio_id") and b["audio_id"] not in visti:
                    visti.add(b["audio_id"])
                    brani.append(b)
        except RuntimeError as exc:
            print(f"[salto] {parole}: {exc}", file=sys.stderr)
    buoni = [b for b in brani if b["audio_id"] not in usati and (b.get("duration_in_ms") or 0) >= 45_000 and b.get("download_url")
             and not re.search(r"feat\.|cover|remix|sped up|christmas|xmas", b.get("title", ""), re.I)]
    random.Random(seme).shuffle(buoni)
    # prima quelli dichiarati strumentali: con le parole cantate si legge peggio
    strumentali = [b for b in buoni if "instrumental" in b["title"].lower()]
    altri = [b for b in buoni if b not in strumentali]
    # se nessuno strumentale parte forte si prende il migliore fra loro, purché l'inizio si senta; gli altri solo alla fine
    for gruppo, minimo in ((strumentali[:12], -11), (altri[:8], -5)):
        ascoltati = []
        for b in gruppo:
            try:
                diff = parte_subito(b["download_url"])
            except Exception as exc:
                print(f"   {b['title']}: non ascoltabile ({exc})", file=sys.stderr)
                continue
            print(f"   {b['title']} | {b.get('display_artist')} | inizio {diff:+} dB")
            ascoltati.append((diff, b))
            if diff > -5:
                break
        if ascoltati:
            diff, b = max(ascoltati, key=lambda t: t[0])
            if diff > minimo:
                return {"id": b["audio_id"], "titolo": b["title"], "artista": b.get("display_artist", ""), "stile": stile}
    return None


def per_post():
    file = ROOT / "out" / "post.json"
    post = json.loads(file.read_text(encoding="utf-8"))
    registro = json.loads((ROOT / "posted.json").read_text(encoding="utf-8"))
    usati = {p["brano"]["id"] for p in registro[-SENZA_RIPETERE:] if p.get("brano")}
    stile = post.get("musica") if post.get("musica") in RICERCHE else "curiosa"
    brano = scegli(stile, post["titolo"], usati)
    post.pop("brano", None)
    if brano:
        post["brano"] = brano
        print(f"Brano: {brano['titolo']} di {brano['artista']}")
    else:
        print("Nessun brano adatto: il Reel esce con la nostra musica.")
    file.write_text(json.dumps(post, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    if sys.argv[1:] == ["--scegli"]:
        per_post()
        sys.exit(0)
    for parole in sys.argv[1:] or [""]:
        print(f"== {parole or 'tendenze'}")
        for b in cerca(parole)[:25]:
            print("  ", b.get("audio_id"), "|", b.get("title"), "|", b.get("display_artist") or b.get("ig_username"), "|", round((b.get("duration_in_ms") or 0) / 1000), "s")
