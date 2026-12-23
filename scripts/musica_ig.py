#!/usr/bin/env python3
"""Cerca brani nella libreria musicale di Instagram con l'API ufficiale (Instagram Audio API, solo con login Facebook).
Restituisce solo musica che Meta autorizza per la pubblicazione tramite API. Sola lettura: non pubblica niente.

Variabili d'ambiente: IG_USER_ID, IG_ACCESS_TOKEN, IG_GRAPH (facoltativa).
Uso: python scripts/musica_ig.py "lofi instrumental" "ambient cinematic"      (senza parole: i brani di tendenza)"""
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

GRAPH = os.environ.get("IG_GRAPH", "https://graph.facebook.com/v27.0").rstrip("/")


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


if __name__ == "__main__":
    for parole in sys.argv[1:] or [""]:
        print(f"== {parole or 'tendenze'}")
        try:
            brani = cerca(parole)
        except RuntimeError as exc:
            print("  ", exc)
            continue
        if not brani:
            print("   nessun risultato")
        if brani:
            print("   campi:", ", ".join(sorted(brani[0])))
        for b in brani[:25]:
            print("  ", b.get("audio_id") or b.get("id"), "|", b.get("title"), "|", b.get("display_artist") or b.get("ig_username"), "|",
                  round((b.get("duration_in_ms") or 0) / 1000), "s |", "anche per inserzioni" if b.get("is_ads_eligible") else "")
