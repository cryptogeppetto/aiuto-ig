#!/usr/bin/env python3
"""Guarda da vicino un pezzo di un video, per scegliere o controllare una scena.

Uso: python scripts/fotogrammi.py s1v2 12.5 3      (id del video in out/candidati-video.json, inizio, durata)
     python scripts/fotogrammi.py reel 4 6         (il Reel già montato)
Scrive out/fotogrammi.jpg: 12 fotogrammi a distanza regolare, con il secondo scritto sopra. Al massimo 30 secondi per volta."""
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from trova_video import FONT, OUT, ROOT  # noqa: E402


def main():
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    nome, inizio, durata = sys.argv[1], max(0.0, float(sys.argv[2])), min(30.0, max(0.5, float(sys.argv[3])))
    if nome == "reel":
        file = OUT / "reel.mp4"
    else:
        video = {v["id"]: v for c in json.loads((OUT / "candidati-video.json").read_text(encoding="utf-8")) for v in c["video"]}
        if nome not in video:
            sys.exit(f"Il video {nome} non esiste")
        file = ROOT / video[nome]["file"]
    passo = durata / 12
    # -copyts tiene i secondi del video originale nelle scritte
    secondo = "%{eif\\:t\\:d}.%{eif\\:mod(t*10\\,10)\\:d}"
    filtro = (f"select='gte(t,{inizio:.3f})*(isnan(prev_selected_t)+gte(t-prev_selected_t,{passo - 0.005:.3f}))',scale=480:-2,"
              f"drawtext=fontfile='{FONT}':text='{secondo}':x=8:y=8:fontsize=30:fontcolor=white:box=1:boxcolor=black@0.7:boxborderw=5,tile=4x3")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{inizio:.3f}", "-t", f"{durata + 0.1:.3f}", "-copyts", "-i", str(file), "-vf", filtro,
                    "-frames:v", "1", "-q:v", "3", "-update", "1", str(OUT / "fotogrammi.jpg")], check=True, timeout=120)
    print("Pronto out/fotogrammi.jpg")


if __name__ == "__main__":
    main()
