"""Monta un Reel 9:16 (1080x1920) da out/video-clip.mp4 e dal campo "reel" di out/post.json.

"reel" è una lista di cartelli, mostrati uno dopo l'altro sopra il video, in parti uguali o per i "secondi" indicati:
  [{"testo": "Questo film l'ha disegnato *un programma scritto dall'IA*"}, ...]
Gli asterischi evidenziano in arancio. Ogni cartello può avere anche "commento", "umore" e "secondi";
"copertina_secondi" nel post sceglie il fotogramma di copertina, "musica" lo stile della colonna sonora (vedi musica.py). Sotto il video: Quadro col commento del post, fonte e handle.
Scrive out/reel.mp4 e out/media.json ([{"tipo": "reel", ...}]).
"""
import html
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import musica  # noqa: E402
from render import ROOT, personaggio_svg, scatta  # noqa: E402

W, H = 1080, 1920


def evidenzia(t):
    return re.sub(r"\*(.+?)\*", r'<span class="ev">\1</span>', html.escape(t))


def pagina(brand, testo, commento, fonte, umore, video_y, video_h, conta):
    pal = brand["palette"]
    quadro = personaggio_svg(umore or "sorpreso", {"corpo": pal["arancio"], "occhi": pal["beige"], "tratti": pal["nero"]})
    fumetto = (f'<div class="fum"><div class="box">{html.escape(commento)}</div><div class="masc">{quadro}</div></div>' if commento else "")
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>
@font-face {{ font-family: 'Inter'; font-weight: 400; src: url('{(ROOT / "templates/fonts/Inter-Regular.otf").as_uri()}'); }}
@font-face {{ font-family: 'Inter'; font-weight: 700; src: url('{(ROOT / "templates/fonts/Inter-Bold.otf").as_uri()}'); }}
@font-face {{ font-family: 'Inter'; font-weight: 800; src: url('{(ROOT / "templates/fonts/Inter-ExtraBold.otf").as_uri()}'); }}
* {{ margin: 0; padding: 0; box-sizing: border-box; }}
body {{ width: {W}px; height: {H}px; background: {pal["nero"]}; color: {pal["beige"]}; font-family: Inter; font-feature-settings: 'cv08' 1; position: relative; overflow: hidden; }}
.logo {{ position: absolute; left: 64px; top: 120px; display: flex; font-weight: 800; font-size: 40px; }}
.logo b {{ background: {pal["arancio"]}; color: {pal["beige"]}; padding: 4px 10px; }}
.logo i {{ font-style: normal; background: {pal["beige"]}; color: {pal["nero"]}; padding: 4px 10px; }}
.conta {{ position: absolute; right: 64px; top: 124px; display: flex; gap: 10px; }}
.conta span {{ width: 18px; height: 18px; border: 2px solid {pal["beige"]}; }}
.conta span.on {{ background: {pal["arancio"]}; border-color: {pal["arancio"]}; }}
.testo {{ position: absolute; left: 64px; right: 64px; bottom: {H - video_y + 56}px; font-weight: 800; font-size: 74px; line-height: 1.08; letter-spacing: -1.5px; text-wrap: balance; }}
.ev {{ color: {pal["arancio"]}; }}
.video {{ position: absolute; left: 0; top: {video_y}px; width: {W}px; height: {video_h}px; background: #0f0; }}
.fum {{ position: absolute; left: 64px; right: 64px; top: {video_y + video_h + 64}px; display: flex; align-items: center; gap: 0; }}
.box {{ position: relative; flex: 1; border: 2px solid {pal["beige"]}; padding: 22px 26px; font-size: 34px; font-weight: 700; margin-right: 34px; }}
.box::after {{ content: ""; position: absolute; right: -26px; top: 50%; margin-top: -16px; border-left: 26px solid {pal["beige"]}; border-top: 16px solid transparent; border-bottom: 16px solid transparent; }}
.masc {{ width: 120px; height: 120px; flex: none; }} .masc svg {{ width: 100%; height: 100%; display: block; }}
.piede {{ position: absolute; left: 64px; right: 64px; top: {video_y + video_h + 250}px; display: flex; justify-content: space-between; font-size: 26px; }}
.piede .h {{ color: {pal["arancio"]}; font-weight: 700; font-size: 30px; }}
</style></head><body>
<div class="logo"><b>{html.escape(brand["logotipo"]["evidenziato"])}</b><i>{html.escape(brand["logotipo"]["resto"])}</i></div>
<div class="conta">{conta}</div>
<div class="testo">{evidenzia(testo)}</div>
<div class="video"></div>
{fumetto}
<div class="piede"><span>Video: {html.escape(fonte)}</span><span class="h">{html.escape(brand["handle"])}</span></div>
<script>document.fonts.ready.then(() => document.body.dataset.pronto = 1)</script>
</body></html>"""


def main():
    out = ROOT / "out"
    post = json.loads((out / "post.json").read_text(encoding="utf-8"))
    brand = json.loads((ROOT / "config" / "brand.json").read_text(encoding="utf-8"))
    clip = out / "video-clip.mp4"
    cartelli = post.get("reel") or [{"testo": post["titolo"]}]
    info = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                                               "stream=width,height:format=duration", "-of", "json", str(clip)]))
    vw, vh = info["streams"][0]["width"], info["streams"][0]["height"]
    durata = float(info["format"]["duration"])
    video_h = round(W * vh / vw / 2) * 2
    video_y = round((H - video_h) / 2 / 2) * 2 + (40 if video_h < 700 else 0)  # video basso: un po' sotto il centro; video alto: al centro, perché in fondo Instagram copre con i suoi pulsanti
    fonte = (post.get("video_esterno") or {}).get("credito", "").replace("Video: ", "") or post["fonte_nome"]
    n = len(cartelli)
    lavori = []
    for i, c in enumerate(cartelli):
        conta = "".join(f'<span class="{"on" if j == i else ""}"></span>' for j in range(n)) if n > 1 else ""
        lavori.append((pagina(brand, c["testo"], c.get("commento", post.get("commento", "")), fonte, c.get("umore") or post.get("umore"), video_y, video_h, conta),
                       out / f"_reel{i}.png"))
    scatta(lavori, W, H)
    # sfondo che cambia a ogni cartello, video sopra al suo posto
    tempi = [float(c.get("secondi") or durata / n) for c in cartelli]
    inizi = [sum(tempi[:i]) for i in range(n)]
    cmd = ["ffmpeg", "-v", "error", "-y", "-i", str(clip)]
    for i in range(n):
        cmd += ["-loop", "1", "-t", f"{durata:.3f}", "-i", str(out / f"_reel{i}.png")]
    filtri, ultimo = [], "[1:v]"
    for i in range(1, n):
        filtri.append(f"{ultimo}[{i + 1}:v]overlay=enable='gte(t,{inizi[i]:.3f})'[b{i}]")
        ultimo = f"[b{i}]"
    filtri.append(f"[0:v]scale={W}:{video_h},setsar=1[v]")
    filtri.append(f"{ultimo}[v]overlay=0:{video_y}:shortest=1,fps=30,format=yuv420p[o]")
    # Instagram mostra nero i Reel senza traccia audio: se il video non ne ha, si compone una musica nostra (musica.py)
    ha_audio = bool(subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index",
                                             "-of", "csv=p=0", str(clip)]).strip())
    if not ha_audio:
        try:
            print("Musica:", musica.per_reel({**post, "reel": cartelli}, durata, out / "_musica.wav", out / "_effetti.wav"))
            cmd += ["-i", str(out / "_musica.wav")]
        except Exception as exc:  # senza musica il Reel esce lo stesso, con una traccia muta
            print(f"[musica] non riuscita: {exc}", file=sys.stderr)
            cmd += ["-f", "lavfi", "-t", f"{durata:.3f}", "-i", "anullsrc=channel_layout=stereo:sample_rate=48000"]
    audio = "0:a" if ha_audio else f"{n + 1}:a"
    cmd += ["-filter_complex", ";".join(filtri), "-map", "[o]", "-map", audio,
            "-c:v", "libx264", "-profile:v", "high", "-level", "4.1", "-crf", "20", "-preset", "medium",
            "-g", "60", "-keyint_min", "60", "-sc_threshold", "0", "-maxrate", "8M", "-bufsize", "16M",
            "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", "-t", f"{durata:.3f}", str(out / "reel.mp4")]
    subprocess.run(cmd, check=True)
    media = {"tipo": "reel", "file": "reel.mp4", "copertina": "reel-copertina.jpg"}
    if (out / "_effetti.wav").exists():
        # stesso video con i soli suoni: si usa quando Instagram ci mette sopra un brano della sua libreria
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(out / "reel.mp4"), "-i", str(out / "_effetti.wav"), "-map", "0:v", "-map", "1:a",
                        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(out / "reel-effetti.mp4")], check=True)
        media["file_effetti"] = "reel-effetti.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(post.get("copertina_secondi", 1.5)), "-i", str(out / "reel.mp4"), "-frames:v", "1", "-q:v", "2",
                    str(out / "reel-copertina.jpg")], check=True)
    for i in range(n):
        (out / f"_reel{i}.png").unlink(missing_ok=True)
    for f in ("_musica.wav", "_effetti.wav"):
        (out / f).unlink(missing_ok=True)
    (out / "media.json").write_text(json.dumps([media], indent=2), encoding="utf-8")
    print(f"Pronto out/reel.mp4 ({durata:.1f} s, {n} cartelli)")


if __name__ == "__main__":
    main()
