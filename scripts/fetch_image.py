#!/usr/bin/env python3
"""Trova la foto per il post e la salva in out/foto.jpg.
Ordine: 1) immagine di copertina (og:image) della pagina della notizia, SOLO se il sito è quello di una fonte ufficiale
(i domini dei feed in config/fonti.json, esclusi gli aggregatori: Hacker News e il riassunto di X)  2) Pexels (serve PEXELS_API_KEY)
3) libreria propria in immagini-libreria/<tema>/  4) niente (il render usa il pattern di quadrati).
Aggiunge il credito alla didascalia. Non fallisce mai: senza foto il post esce comunque."""
import json
import os
import random
import shutil
import sys
import urllib.parse
import urllib.request
from datetime import date
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "out"


class _Meta(HTMLParser):
    """Raccoglie le immagini di copertina dichiarate dalla pagina (og:image, twitter:image)."""
    def __init__(self):
        super().__init__()
        self.immagini = []

    def handle_starttag(self, tag, attrs):
        if tag != "meta":
            return
        a = dict(attrs)
        if (a.get("property") or a.get("name") or "").lower() in {"og:image", "og:image:url", "twitter:image", "twitter:image:src"} and a.get("content"):
            self.immagini.append(a["content"].strip())


class _Img(HTMLParser):
    """Immagini dentro la pagina (<img> con src, data-src o srcset): servono per le slide con foto."""
    def __init__(self):
        super().__init__()
        self.url = []

    def handle_starttag(self, tag, attrs):
        if tag not in {"img", "source"}:
            return
        a = dict(attrs)
        srcset = a.get("srcset") or a.get("data-srcset")
        if srcset:
            # il candidato più grande dello srcset
            cand = [c.strip().split(" ") for c in srcset.split(",") if c.strip()]
            cand.sort(key=lambda c: float(c[1].rstrip("wx")) if len(c) > 1 and c[1].rstrip("wx").replace(".", "").isdigit() else 0)
            if cand:
                self.url.append(cand[-1][0])
                return
        for k in ("src", "data-src"):
            if a.get(k) and not a[k].startswith("data:"):
                self.url.append(a[k])
                return


def immagini_extra(html, base_url, esclusa=None, massimo=3):
    """Salva in out/extra-N.jpg fino a 3 immagini grandi e orizzontali della pagina ufficiale (non la copertina)."""
    from PIL import Image
    import io
    for vecchia in OUT.glob("extra-*.jpg"):
        vecchia.unlink()
    p = _Img()
    p.feed(html)
    visti, n = {esclusa}, 0
    for u in p.url:
        u = urllib.parse.urljoin(base_url, u)
        if u in visti or u.lower().split("?")[0].endswith((".svg", ".gif")):
            continue
        visti.add(u)
        try:
            req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0 (compatible; profilo-ig-ai)"})
            with urllib.request.urlopen(req, timeout=30) as r:
                dati = r.read(15_000_000)
            im = Image.open(io.BytesIO(dati)).convert("RGB")
        except Exception:
            continue
        w, h = im.size
        if w < 800 or not 1.0 <= w / h <= 2.4:
            continue
        n += 1
        im.save(OUT / f"extra-{n}.jpg", quality=92)
        if n >= massimo:
            break
    return n


def immagine_copertina(html, base_url):
    m = _Meta()
    m.feed(html)
    return urllib.parse.urljoin(base_url, m.immagini[0]) if m.immagini else None


def domini_ufficiali():
    """Domini dei feed in fonti.json, tranne gli aggregatori: solo da qui si possono prendere immagini."""
    cfg = json.loads((ROOT / "config" / "fonti.json").read_text(encoding="utf-8"))
    domini = set()
    for f in cfg["feed"]:
        host = urllib.parse.urlparse(f["url"]).hostname or ""
        if f.get("aggregatore") or "hnrss" in host or "ycombinator" in host:
            continue
        domini.add(".".join(host.split(".")[-2:]))   # anthropic.com, openai.com, google.com, ...
    return domini


def sito_ufficiale(url):
    host = urllib.parse.urlparse(url).hostname or ""
    return any(host == d or host.endswith("." + d) for d in domini_ufficiali())


def da_fonte(post):
    url = post.get("fonte_url", "")
    if not url or not sito_ufficiale(url):
        return None
    req = {"User-Agent": "Mozilla/5.0 (compatible; profilo-ig-ai)"}
    with urllib.request.urlopen(urllib.request.Request(url, headers=req), timeout=30) as r:
        pagina = r.read(1_500_000).decode("utf-8", "replace")
    img = immagine_copertina(pagina, url)
    try:
        print(f"Immagini per le slide: {immagini_extra(pagina, url, esclusa=img)}")
    except Exception as exc:
        print(f"[foto] immagini per le slide non disponibili: {exc}", file=sys.stderr)
    if not img:
        return None
    with urllib.request.urlopen(urllib.request.Request(img, headers=req), timeout=60) as r:
        if not (r.headers.get("Content-Type", "").startswith("image/")):
            return None
        dati = r.read(15_000_000)
    if len(dati) < 30_000:          # troppo piccola: probabilmente un logo o un'icona
        return None
    (OUT / "foto.jpg").write_bytes(dati)
    return f"Immagine: {post.get('fonte_nome', 'fonte ufficiale')}"


def da_pexels(query, seme):
    chiave = os.environ.get("PEXELS_API_KEY")
    if not chiave or not query:
        return None
    url = "https://api.pexels.com/v1/search?" + urllib.parse.urlencode(
        {"query": query, "orientation": "portrait", "size": "large", "per_page": 15})
    req = urllib.request.Request(url, headers={"Authorization": chiave, "User-Agent": "profilo-ig-ai"})
    with urllib.request.urlopen(req, timeout=30) as r:
        foto = json.loads(r.read()).get("photos", [])
    if not foto:
        return None
    f = random.Random(seme).choice(foto)
    with urllib.request.urlopen(urllib.request.Request(f["src"]["large2x"], headers={"User-Agent": "profilo-ig-ai"}), timeout=60) as r:
        (OUT / "foto.jpg").write_bytes(r.read())
    return f"Foto: {f['photographer']} su Pexels"


def da_libreria(tema, seme):
    cartella = ROOT / "immagini-libreria" / tema
    file = sorted(p for p in cartella.glob("*") if p.suffix.lower() in {".jpg", ".jpeg", ".png"}) if cartella.exists() else []
    if not file:
        return None
    shutil.copy(random.Random(seme).choice(file), OUT / "foto.jpg")
    return ""


def main():
    post_path = OUT / "post.json"
    post = json.loads(post_path.read_text(encoding="utf-8"))
    (OUT / "foto.jpg").unlink(missing_ok=True)
    if not post.get("pubblica"):
        return
    seme = date.today().isoformat() + post["titolo"]
    credito = None
    try:
        credito = da_fonte(post)
    except Exception as exc:
        print(f"[foto] immagine della fonte non disponibile: {exc}", file=sys.stderr)
    try:
        credito = credito if credito is not None else da_pexels(post.get("immagine_query", ""), seme)
    except Exception as exc:
        print(f"[foto] Pexels non disponibile: {exc}", file=sys.stderr)
    if credito is None:
        credito = da_libreria(post.get("tema", "generico"), seme)
    if credito:
        post["didascalia"] = post["didascalia"].rstrip() + "\n" + credito
        post_path.write_text(json.dumps(post, ensure_ascii=False, indent=2), encoding="utf-8")
    print("Foto trovata." if credito is not None else "Nessuna foto: userò il pattern di quadrati.")


if __name__ == "__main__":
    main()
