"""Scarica in out/voce.mp3 la voce generata con Magnific, dal link passato nell'input "voce" del workflow.

Il link è firmato: si legge dall'evento di GitHub e si nasconde nel log, che nel repo pubblico è visibile a tutti.
"""
import json
import os
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOST = "pikaso.cdnpk.net"


def main():
    evento = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
    url = (evento.get("inputs") or {}).get("voce", "").strip()
    if not url:
        sys.exit("Manca il link della voce.")
    print(f"::add-mask::{url}")
    pezzi = urllib.parse.urlsplit(url)
    if pezzi.scheme != "https" or pezzi.hostname != HOST:
        sys.exit("Il link della voce non è di Magnific.")
    try:
        with urllib.request.urlopen(url, timeout=60) as r:
            dati = r.read(20_000_001)
    except urllib.error.HTTPError as exc:
        sys.exit(f"Magnific ha risposto {exc.code}: link scaduto o rifiutato.")
    if len(dati) > 20_000_000:
        sys.exit("File della voce troppo grande.")
    file = ROOT / "out" / "voce.mp3"
    file.parent.mkdir(exist_ok=True)
    file.write_bytes(dati)
    durata = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(file)]))
    print(f"Voce scaricata: {len(dati)} byte, {durata:.1f} secondi")


if __name__ == "__main__":
    main()
