#!/usr/bin/env python3
"""Taglia e unisce le scene indicate nei cartelli di out/post.json e scrive out/video-clip.mp4, poi tocca a reel.py.

Ogni cartello del campo "reel" ha "scene": [{"video": "s1v2", "inizio": 12.5, "durata": 3}, ...].
"area" nel post è il riquadro del video: "4:3" (di norma), "16:9" se ai bordi c'è qualcosa da non tagliare, "5:4" per video verticali.
Con --controlla verifica soltanto e stampa i problemi, uno per riga (codice di uscita 1 se ce ne sono)."""
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from musica import STILI  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "out"
AREE = {"4:3": (1080, 810), "16:9": (1080, 608), "5:4": (1080, 864)}
UMORI = {"neutro", "sorpreso", "scettico", "pensieroso", "contento", "in_panico", "sollevato"}


def problemi(post, video):
    p = []
    if post.get("area", "4:3") not in AREE:
        p.append('area: deve essere "4:3", "16:9" o "5:4"')
    cartelli = post.get("reel") or []
    usati = [video[s["video"]] for c in cartelli for s in c.get("scene") or [] if s.get("video") in video]
    if post.get("area", "4:3") != "16:9" and any(v["altezza"] < 540 for v in usati):
        p.append('area: alcuni video sono piccoli, con "16:9" si sgranano meno')
    if not 4 <= len(cartelli) <= 6:
        p.append(f"reel: servono da 4 a 6 cartelli, ce ne sono {len(cartelli)}")
    totale = 0.0
    for i, c in enumerate(cartelli, start=1):
        testo = c.get("testo", "").replace("*", "")
        if not testo or len(testo) > 58:
            p.append(f"cartello {i}: il testo deve stare tra 1 e 58 caratteri, ne ha {len(testo)}")
        if c.get("testo", "").count("*") not in (0, 2):
            p.append(f"cartello {i}: gli asterischi devono racchiudere un solo gruppo di parole")
        if not 1 <= len(c.get("commento", "")) <= 38:
            p.append(f"cartello {i}: il commento deve stare tra 1 e 38 caratteri, ne ha {len(c.get('commento', ''))}")
        if c.get("umore") not in UMORI:
            p.append(f"cartello {i}: umore non valido")
        durata = 0.0
        for s in c.get("scene") or []:
            v = video.get(s.get("video"))
            if not v:
                p.append(f"cartello {i}: il video {s.get('video')} non esiste")
                continue
            a, d = float(s.get("inizio", -1)), float(s.get("durata", 0))
            if d < 1 or a < 0 or a + d > v["durata"] - 0.05:
                p.append(f"cartello {i}: scena {s['video']} da {a} per {d} s fuori misura (il video dura {v['durata']} s, minimo 1 s)")
            durata += d
        if not 4 <= durata <= 9:
            p.append(f"cartello {i}: le scene devono durare in tutto tra 4 e 9 secondi, durano {durata:.1f}")
        totale += durata
    if cartelli and not 20 <= totale <= 38:
        p.append(f"reel: la durata totale deve stare tra 20 e 38 secondi, è {totale:.1f}")
    if post.get("musica") not in STILI:
        p.append(f"musica: deve essere uno di questi stili: {', '.join(STILI)}")
    didascalia = post.get("didascalia", "")
    if not 200 <= len(didascalia) <= 850:
        p.append(f"didascalia: deve stare tra 200 e 850 caratteri (fonte compresa), ne ha {len(didascalia)}")
    if not 3 <= len(post.get("hashtag", [])) <= 5:
        p.append("hashtag: da 3 a 5")
    for k in ("titolo", "fonte_nome", "fonte_url", "umore"):
        if not post.get(k):
            p.append(f"{k}: manca")
    return p


def sistema_didascalia(testo):
    """Paragrafi separati da una riga vuota, fonte e indirizzo attaccati tra loro in fondo."""
    righe = [" ".join(r.split()) for r in testo.replace("\\n", "\n").split("\n") if r.strip()]
    righe = [re.sub(r"^(Da provare|Per approfondire|Fonte e video|Fonte):\s*", r"\1: ", r).replace("https://", "") for r in righe]
    fondo = [r for r in righe if re.match(r"(Da provare|Per approfondire|Fonte)", r)]
    return "\n\n".join([r for r in righe if r not in fondo] + ["\n".join(fondo)]).strip()


def main():
    post = json.loads((OUT / "post.json").read_text(encoding="utf-8"))
    if not post.get("pubblica"):
        print("Nessun Reel:", post.get("motivo", ""))
        return 0
    video = {v["id"]: v for c in json.loads((OUT / "candidati-video.json").read_text(encoding="utf-8")) for v in c["video"]}
    guai = problemi(post, video)
    if guai:
        print("\n".join(guai))
        return 1
    if "--controlla" in sys.argv:
        return 0
    w, h = AREE[post.get("area", "4:3")]
    cmd, filtri = ["ffmpeg", "-v", "error", "-y"], []
    for c in post["reel"]:
        fotogrammi = 0
        for s in c["scene"]:
            n, quanti = len(filtri), round(float(s["durata"]) * 30)
            cmd += ["-ss", str(s["inizio"]), "-t", f"{float(s['durata']) + 0.2:.3f}", "-i", str(ROOT / video[s["video"]]["file"])]
            # se in coda manca un fotogramma si ripete l'ultimo, così i cartelli restano a tempo
            filtri.append(f"[{n}:v]fps=30,scale={w}:{h}:force_original_aspect_ratio=increase:flags=lanczos,crop={w}:{h},setsar=1,"
                          f"tpad=stop_mode=clone:stop_duration=1,trim=end_frame={quanti},setpts=PTS-STARTPTS[v{n}]")
            fotogrammi += quanti
        c["secondi"] = round(fotogrammi / 30, 3)
    n = len(filtri)
    filtri.append("".join(f"[v{i}]" for i in range(n)) + f"concat=n={n}:v=1:a=0,format=yuv420p[o]")
    cmd += ["-filter_complex", ";".join(filtri), "-map", "[o]", "-c:v", "libx264", "-preset", "veryfast", "-crf", "15", str(OUT / "video-clip.mp4")]
    subprocess.run(cmd, check=True)
    post["formato"] = "reel"
    post["didascalia"] = sistema_didascalia(post["didascalia"])
    post["video_esterno"] = {"credito": f"Video: {post['fonte_nome']}"}
    (OUT / "post.json").write_text(json.dumps(post, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Scene unite: {sum(c['secondi'] for c in post['reel']):.1f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
