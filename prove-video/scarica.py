"""Scarica il video mp4 più grande da ogni pagina (o il file mp4 indicato) di scarica.json e lo salva a 1080 px di altezza in riprese/.
Le foto (.jpg, .png) si salvano così come sono, al massimo 2400 px; le .gif diventano mp4."""
import json
import re
import subprocess
import urllib.parse
import urllib.request
from pathlib import Path

QUI = Path(__file__).parent
DEST = QUI / "riprese"
DEST.mkdir(exist_ok=True)


def apri(url, metodo="GET"):
    req = urllib.request.Request(url.replace(" ", "%20"), headers={"User-Agent": "Mozilla/5.0"}, method=metodo)
    return urllib.request.urlopen(req, timeout=60)


note = {}
for nome, pagina in json.loads((QUI / "scarica.json").read_text(encoding="utf-8")).items():
    if (DEST / f"{nome}.mp4").exists():
        continue
    try:
        if pagina.lower().endswith((".jpg", ".png", ".gif")):
            est = pagina.lower()[-4:]
            grezzo = Path("/tmp") / f"{nome}{est}"
            with apri(pagina) as r:
                grezzo.write_bytes(r.read())
            if est == ".gif":
                subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(grezzo), "-vf", "crop=floor(iw/2)*2:floor(ih/2)*2", "-c:v", "libx264", "-crf", "14",
                                "-pix_fmt", "yuv420p", str(DEST / f"{nome}.mp4")], check=True)
            else:
                subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(grezzo), "-vf", "scale='min(2400,iw)':-2", "-q:v", "2", str(DEST / f"{nome}.jpg")], check=True)
            note[nome] = {"file": pagina, "byte": grezzo.stat().st_size}
            continue
        if "/wp-json/" in pagina:  # ricerca nei siti WordPress (NOAA Ocean Exploration): solo l'elenco, niente download
            with apri(pagina) as r:
                note[nome] = [{k: (v.get("rendered", "")[:400] if isinstance(v, dict) else v) for k, v in x.items()
                               if k in ("title", "caption", "source_url", "url", "link", "mime_type", "subtype")} for x in json.loads(r.read())]
            continue
        if pagina.lower().endswith((".mp4", ".mov")):
            html, base = f'"{pagina}"', pagina
        else:
            with apri(pagina) as r:
                html, base = r.read().decode("utf-8", "replace"), r.url
        pesi = {}
        if nome.endswith("-foto"):  # la foto più grande della pagina
            for f in {urllib.parse.urljoin(base, x.split("?")[0]) for x in re.findall(r"""["'\s(]([^"'\s()]+\.(?:jpg|jpeg|png)[^"'\s()]*)""", html, re.I)}:
                try:
                    with apri(f, "HEAD") as r:
                        pesi[f] = int(r.headers.get("Content-Length") or 0)
                except Exception:
                    pass
            note[nome] = {"file": pesi}
            grezzo = Path("/tmp") / nome
            with apri(max(pesi, key=pesi.get)) as r:
                grezzo.write_bytes(r.read())
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(grezzo), "-vf", "scale='min(2400,iw)':-2", "-frames:v", "1", "-q:v", "2", str(DEST / f"{nome}.jpg")], check=True)
            continue
        for f in {urllib.parse.urljoin(base, x) for x in re.findall(r"""["']([^"']+\.(?:mp4|mov))["']""", html, re.I)}:
            try:
                with apri(f, "HEAD") as r:
                    pesi[f] = int(r.headers.get("Content-Length") or 0)
            except Exception as exc:
                note[f] = str(exc)
        note[nome] = {"file": pesi, "testo": re.sub(r"\s+", " ", re.sub(r"<script.*?</script>|<style.*?</style>|<[^>]+>", " ", html, flags=re.S))[:3000]}
        scelto = max((f for f in pesi if pesi[f] < 900_000_000), key=pesi.get)
        grezzo = Path("/tmp") / f"{nome}.mp4"
        with apri(scelto) as r:
            grezzo.write_bytes(r.read())
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(grezzo), "-t", "150", "-vf", "scale=-2:'min(1080,ih)'", "-an",
                        "-c:v", "libx264", "-crf", "20", "-maxrate", "4500k", "-bufsize", "9M", "-preset", "veryfast", "-pix_fmt", "yuv420p", str(DEST / f"{nome}.mp4")], check=True)
    except Exception as exc:
        note[nome + "-errore"] = str(exc)
(QUI / "note.json").write_text(json.dumps(note, ensure_ascii=False, indent=1), encoding="utf-8")
