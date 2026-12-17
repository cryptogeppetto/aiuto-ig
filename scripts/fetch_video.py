#!/usr/bin/env python3
"""Cerca un video nella pagina ufficiale della notizia: out/video.mp4 (spezzone) oppure out/fotogramma.jpg (anteprima).
Va lanciato prima di render.py, che li mette come seconda slide del carosello.

Regole:
- solo nei caroselli, e solo se la pagina della notizia è di una fonte ufficiale (stessi domini delle immagini);
- prima cerca un file video nella pagina (og:video, <video>, <source>); se non c'è, prende circa 10 secondi
  dal primo video YouTube incorporato nella pagina ufficiale (serve yt-dlp). Scelta di Matteo del 17/12/2026,
  fatta sapendo che YouTube vieta lo scaricamento e che da GitHub spesso viene bloccato: se fallisce, si va avanti senza video;
- viene adattato a 1080x1350 (4:5) senza tagliarlo: sta al centro su uno sfondo sfocato dello stesso video; massimo 30 secondi;
- il credito va in didascalia. Non fallisce mai: senza video il carosello esce solo con le immagini."""
import json
import re
import subprocess
import sys
import urllib.parse
import urllib.request
from html.parser import HTMLParser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fetch_image import OUT, sito_ufficiale  # noqa: E402

ESTENSIONI = (".mp4", ".webm", ".mov", ".m4v")
MAX_BYTE = 80_000_000
MAX_SECONDI = 30


class _Video(HTMLParser):
    def __init__(self):
        super().__init__()
        self.url = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "meta" and (a.get("property") or a.get("name") or "").lower() in {
                "og:video", "og:video:url", "og:video:secure_url", "twitter:player:stream"} and a.get("content"):
            self.url.append(a["content"].strip())
        if tag in {"video", "source"} and a.get("src"):
            self.url.append(a["src"].strip())


def trova_video(html, base_url):
    p = _Video()
    p.feed(html)
    candidati = [urllib.parse.urljoin(base_url, u) for u in p.url]
    return [u for u in candidati if urllib.parse.urlparse(u).path.lower().endswith(ESTENSIONI)]


YT_ID = re.compile(r'(?:youtube(?:-nocookie)?\.com/(?:embed/|watch\?v=|shorts/)|youtu\.be/)([A-Za-z0-9_-]{11})')
SECONDI_YT = 10


X_POST = re.compile(r'https?://(?:www\.)?(?:x|twitter)\.com/[A-Za-z0-9_]+/status/[0-9]+')


def trova_youtube(html):
    """Primo video YouTube incorporato o linkato nella pagina, come URL; altrimenti il primo post di X linkato (tentativo)."""
    m = YT_ID.search(html)
    if m:
        return f"https://www.youtube.com/watch?v={m.group(1)}"
    m = X_POST.search(html)
    return m.group(0) if m else None


def spezzone_youtube(url, dst):
    """Scarica circa 10 secondi presi verso un terzo del video (gli inizi sono spesso loghi e titoli)."""
    r = subprocess.run(["yt-dlp", "--js-runtimes", "node", "--no-playlist", "--print", "duration", url], capture_output=True, text=True, timeout=120)
    try:
        tot = float(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        tot = 0.0
    inizio = max(0.0, min(tot * 0.3, tot - SECONDI_YT)) if tot else 0.0
    r = subprocess.run(["yt-dlp", "--js-runtimes", "node", "--no-playlist", "-f", "bv*[height<=1080][ext=mp4]+ba[ext=m4a]/b[ext=mp4]/b",
                    "--download-sections", f"*{inizio:.0f}-{inizio + SECONDI_YT:.0f}", "--force-keyframes-at-cuts",
                    "--merge-output-format", "mp4", "-o", str(dst), url], capture_output=True, text=True, timeout=300)
    if r.returncode != 0:
        print("yt-dlp:", "\n".join((r.stderr or r.stdout).strip().splitlines()[-6:]))
        raise RuntimeError("spezzone non scaricato")


def fotogramma_youtube(vid, dst):
    """Immagine di anteprima del video (quella che YouTube mostra a tutti). Vero se salvata."""
    for qual in ("maxresdefault", "sddefault", "hqdefault"):
        try:
            scarica(f"https://i.ytimg.com/vi/{vid}/{qual}.jpg", dst)
            if dst.stat().st_size > 5000:
                return True
        except Exception:
            continue
    return False


def durata(file):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(file)],
                       capture_output=True, text=True)
    try:
        return float(r.stdout.strip())
    except ValueError:
        return 0.0


def converti(origine, destinazione):
    """4:5 senza tagli: video al centro, sfondo sfocato e scurito dello stesso video."""
    filtro = ("[0:v]split[a][b];"
              "[a]scale=1080:1350:force_original_aspect_ratio=increase,crop=1080:1350,boxblur=30:5,eq=brightness=-0.12[sfondo];"
              "[b]scale=1080:1350:force_original_aspect_ratio=decrease[primo];"
              "[sfondo][primo]overlay=(W-w)/2:(H-h)/2,fps=30,format=yuv420p[v]")
    cmd = ["ffmpeg", "-y", "-i", str(origine), "-t", str(MAX_SECONDI), "-filter_complex", filtro, "-map", "[v]", "-map", "0:a?",
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "27", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(destinazione)]
    subprocess.run(cmd, check=True, capture_output=True)


def orizzontale(file):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0", str(file)],
                       capture_output=True, text=True)
    try:
        w, h = (int(v) for v in r.stdout.strip().split(",")[:2])
        return w / h >= 1.3
    except ValueError:
        return False


def prepara(origine, inizio=0.0):
    """Video orizzontale -> out/video-clip.mp4 (render.py lo mette nella cornice con titolo e credito).
    Verticale o quadrato -> out/video.mp4 già in 4:5 con lo sfondo sfocato."""
    (OUT / "video-clip.mp4").unlink(missing_ok=True)
    if orizzontale(origine):
        subprocess.run(["ffmpeg", "-y", "-ss", str(inizio), "-i", str(origine), "-t", str(MAX_SECONDI), "-an", "-c:v", "libx264",
                        "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", str(OUT / "video-clip.mp4")], check=True, capture_output=True)
    else:
        converti(origine, OUT / "video.mp4")


def fotogrammi_extra(origine):
    """Due fotogrammi del video (a 40% e 75%) come immagini per le slide con foto, solo se orizzontale."""
    if not orizzontale(origine):
        return
    tot = durata(origine)
    for n, quota in enumerate((0.4, 0.75), start=1):
        subprocess.run(["ffmpeg", "-y", "-ss", f"{tot * quota:.2f}", "-i", str(origine), "-frames:v", "1", "-q:v", "2",
                        str(OUT / f"extra-v{n}.jpg")], capture_output=True)


def scarica(url, dst):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; profilo-ig-ai)"})
    with urllib.request.urlopen(req, timeout=90) as r:
        dati = r.read(MAX_BYTE + 1)
    if len(dati) > MAX_BYTE:
        raise ValueError("video troppo grande")
    dst.write_bytes(dati)


def main():
    post_path = OUT / "post.json"
    post = json.loads(post_path.read_text(encoding="utf-8"))
    (OUT / "video.mp4").unlink(missing_ok=True)
    (OUT / "fotogramma.jpg").unlink(missing_ok=True)
    (OUT / "video-clip.mp4").unlink(missing_ok=True)
    if not post.get("pubblica") or post.get("formato") != "carosello":
        return
    url = post.get("fonte_url", "")
    if not url or not sito_ufficiale(url):
        return
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; profilo-ig-ai)"})
    with urllib.request.urlopen(req, timeout=30) as r:
        pagina = r.read(1_500_000).decode("utf-8", "replace")
    trovati = trova_video(pagina, url)
    grezzo = OUT / "video-originale.mp4"
    nome = post.get("fonte_nome", "fonte ufficiale")
    credito = f"Video: {nome}"
    if trovati:
        scarica(trovati[0], grezzo)
    else:
        esterno = trova_youtube(pagina)
        if not esterno:
            print("Nessun video nella pagina della notizia.")
            return
        su_youtube = "youtu" in esterno
        dove = "YouTube" if su_youtube else "X"
        credito = f"Video: {nome}, dal suo canale {dove}" if su_youtube else f"Video: {nome}, dal suo profilo X"
        try:
            spezzone_youtube(esterno, grezzo)
        except Exception as exc:
            print(f"Spezzone non scaricato ({exc}): provo con il fotogramma.")
            m = YT_ID.search(esterno)
            if not m or not fotogramma_youtube(m.group(1), OUT / "fotogramma.jpg"):
                print("Niente fotogramma: il post esce senza video.")
                return
            post["video_esterno"] = {"dove": dove, "fonte": nome}
            post["didascalia"] = post["didascalia"].rstrip() + f"\nIl video completo è sul canale YouTube di {nome}. Immagine: {nome}"
            post_path.write_text(json.dumps(post, ensure_ascii=False, indent=2), encoding="utf-8")
            print("Fotogramma salvato: diventa la seconda slide.")
            return
    if durata(grezzo) < 3:
        print("Video troppo corto: lo salto.")
        return
    prepara(grezzo)
    fotogrammi_extra(grezzo)
    grezzo.unlink(missing_ok=True)
    post["didascalia"] = post["didascalia"].rstrip() + "\n" + credito
    post["video_esterno"] = {**post.get("video_esterno", {}), "credito": credito}
    post_path.write_text(json.dumps(post, ensure_ascii=False, indent=2), encoding="utf-8")
    print("Video pronto: diventa la seconda slide.")


def da_file(file, inizio=0.0, secondi=10):
    """Uso a mano, per un video scaricato da Matteo sul suo Mac: python scripts/fetch_video.py FILE [inizio] [secondi]"""
    global MAX_SECONDI
    MAX_SECONDI = secondi
    prepara(Path(file), inizio)
    fotogrammi_extra(Path(file))
    print("Pronto out/video-clip.mp4 (o out/video.mp4): ora rilancia render.py.")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        da_file(sys.argv[1], float(sys.argv[2]) if len(sys.argv) > 2 else 0.0, float(sys.argv[3]) if len(sys.argv) > 3 else 10)
        sys.exit(0)
    try:
        main()
    except Exception as exc:  # il video è facoltativo
        print(f"[video] non disponibile: {exc}", file=sys.stderr)
