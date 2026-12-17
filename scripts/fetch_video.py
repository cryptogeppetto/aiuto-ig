#!/usr/bin/env python3
"""Cerca un video nella pagina ufficiale della notizia e, se c'è, lo mette come seconda slide del carosello.

Regole:
- solo nei caroselli, e solo se la pagina della notizia è di una fonte ufficiale (stessi domini delle immagini);
- il video viene preso solo se la pagina lo mette a disposizione come file (og:video, <video>, <source>): niente YouTube e simili;
- viene adattato a 1080x1350 (4:5) senza tagliarlo: sta al centro su uno sfondo sfocato dello stesso video; massimo 30 secondi;
- il credito va in didascalia. Non fallisce mai: senza video il carosello esce solo con le immagini."""
import json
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
    if not post.get("pubblica") or post.get("formato") != "carosello":
        return
    url = post.get("fonte_url", "")
    if not url or not sito_ufficiale(url):
        return
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; profilo-ig-ai)"})
    with urllib.request.urlopen(req, timeout=30) as r:
        pagina = r.read(1_500_000).decode("utf-8", "replace")
    trovati = trova_video(pagina, url)
    if not trovati:
        print("Nessun video nella pagina della notizia.")
        return
    grezzo = OUT / "video-originale"
    scarica(trovati[0], grezzo)
    if durata(grezzo) < 3:
        print("Video troppo corto: lo salto.")
        return
    converti(grezzo, OUT / "video.mp4")
    grezzo.unlink(missing_ok=True)

    media_path = OUT / "media.json"
    media = json.loads(media_path.read_text(encoding="utf-8"))
    media.insert(1, {"tipo": "video", "file": "video.mp4"})
    media_path.write_text(json.dumps(media, ensure_ascii=False, indent=2), encoding="utf-8")
    post["didascalia"] = post["didascalia"].rstrip() + f"\nVideo: {post.get('fonte_nome', 'fonte ufficiale')}"
    post_path.write_text(json.dumps(post, ensure_ascii=False, indent=2), encoding="utf-8")
    print("Video aggiunto come seconda slide.")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:  # il video è facoltativo
        print(f"[video] non disponibile: {exc}", file=sys.stderr)
