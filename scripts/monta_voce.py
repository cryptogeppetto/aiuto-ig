#!/usr/bin/env python3
"""Prepara un Reel con voce narrante: taglia le riprese, mette sotto la musica e scrive out/video-clip.mp4. Poi tocca a reel.py.

Uso: python scripts/monta_voce.py curiosita/<cartella> [--senza-voce]
La cartella contiene post.json. Ogni cartello del campo "reel" ha "secondi" e "scene":
  {"video": "percorso nel repo", "inizio": 12.5, "durata": 3, "x": 0.5, "y": 0.5, "zoom": 1, "rallenta": 1}
"durata" è quella nel Reel: con "rallenta": 2 usa metà dei secondi del video. x e y sono il centro del ritaglio (da 0 a 1). "voce_velocita" nel post accelera la voce, che si legge da out/voce.mp3."""
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import musica  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "out"
W, H = 1080, 960


def main():
    cartella = ROOT / sys.argv[1]
    post = json.loads((cartella / "post.json").read_text(encoding="utf-8"))
    OUT.mkdir(exist_ok=True)
    cmd, filtri = ["ffmpeg", "-v", "error", "-y"], []
    for i, c in enumerate(post["reel"], start=1):
        durata = sum(s["durata"] for s in c["scene"])
        if abs(durata - c["secondi"]) > 0.05:
            sys.exit(f"Cartello {i}: le scene durano {durata:.2f} s, il cartello {c['secondi']}")
        for s in c["scene"]:
            n, z, r = len(filtri), s.get("zoom", 1), s.get("rallenta", 1)
            cmd += ["-ss", str(s["inizio"]), "-t", f"{s['durata'] / r + 0.2:.3f}", "-i", str(ROOT / s["video"])]
            filtri.append(f"[{n}:v]{f'setpts={r}*PTS,minterpolate=fps=30:mi_mode=blend' if r != 1 else 'fps=30'},crop='min(iw,ih*{W / H})/{z}':'min(ih,iw/{W / H})/{z}':"
                          f"'clip(iw*{s.get('x', .5)}-ow/2,0,iw-ow)':'clip(ih*{s.get('y', .5)}-oh/2,0,ih-oh)',"
                          f"scale={W}:{H}:flags=lanczos,setsar=1,tpad=stop_mode=clone:stop_duration=1,"
                          f"trim=end_frame={round(s['durata'] * 30)},setpts=PTS-STARTPTS[v{n}]")
    n = len(filtri)
    totale = sum(c["secondi"] for c in post["reel"])
    inizi = [sum(c["secondi"] for c in post["reel"][:i]) for i in range(1, len(post["reel"]))]
    musica.salva(musica.componi(post["musica"], totale, inizi, [], post["titolo"]), OUT / "_base.wav")
    filtri.append("".join(f"[v{i}]" for i in range(n)) + f"concat=n={n}:v=1:a=0,format=yuv420p[o]")
    if "--senza-voce" in sys.argv:
        cmd += ["-i", str(OUT / "_base.wav")]
        filtri.append(f"[{n}:a]aresample=48000[a]")
    else:
        cmd += ["-i", str(OUT / "voce.mp3"), "-i", str(OUT / "_base.wav")]
        filtri.append(f"[{n}:a]aresample=48000,atempo={post.get('voce_velocita', 1)},loudnorm=I=-16:TP=-2,aresample=48000,"
                      "aformat=channel_layouts=stereo,apad,asplit[v][k]")
        filtri.append(f"[{n + 1}:a]aresample=48000,volume=0.55[m];[m][k]sidechaincompress=threshold=0.02:ratio=5:attack=30:release=350[d]")
        filtri.append("[d][v]amix=inputs=2:normalize=0,alimiter=limit=0.9[a]")
    cmd += ["-filter_complex", ";".join(filtri), "-map", "[o]", "-map", "[a]", "-t", f"{totale:.3f}", "-c:v", "libx264", "-preset", "veryfast",
            "-crf", "15", "-c:a", "aac", "-b:a", "256k", str(OUT / "video-clip.mp4")]
    subprocess.run(cmd, check=True)
    (OUT / "_base.wav").unlink()
    (OUT / "post.json").write_text(json.dumps(post, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Montato: {totale:.1f} s, {n} scene")


if __name__ == "__main__":
    main()
