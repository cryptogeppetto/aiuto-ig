"""Scarica il video mp4 più grande da ogni pagina (o il file mp4 indicato) di scarica.json e lo salva a 1080 px di altezza in riprese/."""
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
        if pagina.lower().endswith(".mp4"):
            html, base = f'"{pagina}"', pagina
        else:
            with apri(pagina) as r:
                html, base = r.read().decode("utf-8", "replace"), r.url
        pesi = {}
        for f in {urllib.parse.urljoin(base, x) for x in re.findall(r"""["']([^"']+\.(?:mp4|mov))["']""", html, re.I)}:
            try:
                with apri(f, "HEAD") as r:
                    pesi[f] = int(r.headers.get("Content-Length") or 0)
            except Exception as exc:
                note[f] = str(exc)
        note[nome] = {"file": pesi, "testo": re.sub(r"\s+", " ", re.sub(r"<script.*?</script>|<style.*?</style>|<[^>]+>", " ", html, flags=re.S))[:3000]}
        scelto = max((f for f in pesi if pesi[f] < 400_000_000), key=pesi.get)
        grezzo = Path("/tmp") / f"{nome}.mp4"
        with apri(scelto) as r:
            grezzo.write_bytes(r.read())
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(grezzo), "-t", "150", "-vf", "scale=-2:'min(1080,ih)'", "-an",
                        "-c:v", "libx264", "-crf", "20", "-preset", "veryfast", "-pix_fmt", "yuv420p", str(DEST / f"{nome}.mp4")], check=True)
    except Exception as exc:
        note[nome + "-errore"] = str(exc)
(QUI / "note.json").write_text(json.dumps(note, ensure_ascii=False, indent=1), encoding="utf-8")
