#!/usr/bin/env python3
"""Primo passo del giro dei Reel: tiene solo le storie che hanno un video ufficiale scaricabile.

Parte da out/candidati.json (feed), aggiunge le pagine elenco e i lavori di ricerca indicati in config/fonti.json
("video"), apre ogni pagina ufficiale e cerca file video diretti (mp4, webm, mov). Scarica i migliori in out/fonti-video/
e per ognuno prepara un provino: una griglia di fotogrammi con il secondo scritto sopra, da guardare per scegliere le scene.
Scrive out/candidati-video.json. YouTube, X e Vimeo non si usano: servono file pubblicati sulla pagina ufficiale.
Esce con codice 3 se non trova niente."""
import html
import json
import re
import subprocess
import sys
import urllib.parse
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fetch_image import OUT, ROOT, sito_ufficiale  # noqa: E402

UA = {"User-Agent": "Mozilla/5.0 (compatible; profilo-ig-ai)"}
FILE_VIDEO = re.compile(r"""(?<![\w.:/-])(?:https?:)?/[^\s"'<>\\()]+?\.(?:mp4|webm|mov|m4v)(?:\?[^\s"'<>\\()]*)?""", re.I)
MAX_BYTE = 70_000_000
VIDEO_PER_STORIA = 3
VIDEO_MASSIMI = 7
MAX_STORIE = 10
FONT = ROOT / "templates" / "fonts" / "Inter-Bold.otf"


def leggi(url, massimo=3_000_000):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=25) as r:
        return r.read(massimo).decode("utf-8", "replace"), r.geturl()


def da_pagina_elenco(voce):
    """Siti senza feed: i primi link della pagina delle novità (i più recenti stanno in alto)."""
    testo, base = leggi(voce["url"])
    visti, storie = set(), []
    for href, dentro in re.findall(r'<a\b[^>]*href="([^"#?]+)[^"]*"[^>]*>(.*?)</a>', testo, re.S):
        link = urllib.parse.urljoin(base, html.unescape(href)).rstrip("/")
        if link in visti or not re.search(voce["link"], link) or link == voce["url"].rstrip("/"):
            continue
        visti.add(link)
        titolo = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", dentro)).split())
        storie.append({"titolo": titolo[:160] or link.rsplit("/", 1)[-1], "link": link, "data": None, "sommario": "", "fonte": voce["nome"]})
        if len(storie) >= voce.get("max_voci", 8):
            break
    return storie


def da_ricerche(voce):
    """Lavori di ricerca più votati su Hugging Face: si usa la pagina ufficiale del progetto, che di solito ha le demo."""
    testo, _ = leggi(voce["url"], 8_000_000)
    storie = []
    for x in json.loads(testo):
        p = x.get("paper", x)
        pagina = p.get("projectPage")
        if not pagina or not pagina.startswith("http"):
            continue
        storie.append({"titolo": p.get("title", ""), "link": pagina, "data": p.get("publishedAt"), "voti": p.get("upvotes", 0),
                       "sommario": (p.get("ai_summary") or p.get("summary") or "")[:600], "fonte": voce["nome"], "ufficiale": True})
    storie.sort(key=lambda s: s["voti"], reverse=True)
    return storie[: voce.get("max_voci", 15)]


def raccogli():
    cfg = json.loads((ROOT / "config" / "fonti.json").read_text(encoding="utf-8")).get("video", {})
    gia = {p["fonte_url"].rstrip("/") for p in json.loads((ROOT / "posted.json").read_text(encoding="utf-8"))}
    storie = []
    file = OUT / "candidati.json"
    if file.exists():
        escluse = cfg.get("escludi", [])   # testate giornalistiche: i loro video non sono la fonte ufficiale
        storie += [c for c in json.loads(file.read_text(encoding="utf-8")) if sito_ufficiale(c["link"]) and not any(e in c["link"] for e in escluse)]
    for voce in cfg.get("pagine", []):
        try:
            nuove = da_ricerche(voce) if voce.get("tipo") == "ricerche" else da_pagina_elenco(voce)
        except Exception as exc:  # una fonte che non risponde non ferma le altre
            print(f"[salto] {voce['nome']}: {exc}", file=sys.stderr)
            continue
        storie += [{**s, "ufficiale": True} for s in nuove]
    uniche, visti = [], set()
    for s in storie:
        chiave = s["link"].rstrip("/")
        if chiave not in visti and chiave not in gia:
            visti.add(chiave)
            uniche.append(s)
    return uniche


def indirizzi_video(testo, base):
    testo = html.unescape(testo.replace("\\u002F", "/").replace("\\/", "/").replace("\\u0026", "&"))
    grezzi = re.findall(r"""<(?:video|source)\b[^>]*\bsrc=["']([^"']+\.(?:mp4|webm|mov|m4v)[^"']*)""", testo, re.I)
    grezzi += FILE_VIDEO.findall(testo)
    visti, fuori = set(), []
    for u in grezzi:
        u = urllib.parse.urljoin(base, u)
        nome = urllib.parse.urlparse(u).path.rsplit("/", 1)[-1].lower()
        radice = re.sub(r"([-_.](mobile|desktop|small|large|sm|lg|\d{3,4}p?|\d+x\d+))+$", "", nome.rsplit(".", 1)[0])
        if radice not in visti:
            visti.add(radice)
            fuori.append(u)
    return fuori


def misura(file_o_url, tempo=30):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height:format=duration",
                        "-of", "json", str(file_o_url)], capture_output=True, text=True, timeout=tempo)
    d = json.loads(r.stdout or "{}")
    s = (d.get("streams") or [{}])[0]
    return int(s.get("width", 0)), int(s.get("height", 0)), float(d.get("format", {}).get("duration", 0) or 0)


def esamina(storia):
    """Trova i file video della pagina e tiene quelli abbastanza grandi e lunghi."""
    try:
        testo, base = leggi(storia["link"])
    except Exception as exc:
        return storia, [], f"pagina non leggibile ({exc})"
    trovati = indirizzi_video(testo, base)
    buoni = []
    for u in trovati[:16]:
        try:
            w, h, d = misura(u)
        except Exception:
            continue
        if min(w, h) >= 540 and 3 <= d <= 900:
            buoni.append({"url": u, "larghezza": w, "altezza": h, "durata": round(d, 1)})
        # se i video sono brevi se ne prendono di più, così le scene non si ripetono
        if len(buoni) == VIDEO_MASSIMI or (len(buoni) >= VIDEO_PER_STORIA and sum(v["durata"] for v in buoni) >= 60):
            break
    return storia, buoni, f"{len(trovati)} file video, {len(buoni)} adatti"


def scarica(url, dst):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=90) as r:
        dati = r.read(MAX_BYTE + 1)
    if len(dati) > MAX_BYTE:
        raise ValueError("troppo pesante")
    dst.write_bytes(dati)


def provino(file, durata, dst):
    """Griglia di al massimo 20 fotogrammi, con il secondo scritto in alto a sinistra. Restituisce i secondi in cui cambia inquadratura."""
    passo = max(0.5, durata / 20)
    righe = min(4, max(1, -(-int(durata / passo) // 5)))
    secondo = "%{eif\\:t\\:d}.%{eif\\:mod(t*10\\,10)\\:d}"
    filtro = (f"[0:v]scale=360:-2,split[a][b];"
              f"[a]select='isnan(prev_selected_t)+gte(t-prev_selected_t,{passo:.3f})',"
              f"drawtext=fontfile='{FONT}':text='{secondo}':x=8:y=8:fontsize=26:fontcolor=white:box=1:boxcolor=black@0.7:boxborderw=5,tile=5x{righe}[griglia];"
              f"[b]select='gt(scene,0.3)',metadata=print:file=-[tagli]")
    r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(file), "-filter_complex", filtro,
                        "-map", "[griglia]", "-frames:v", "1", "-q:v", "4", "-update", "1", str(dst), "-map", "[tagli]", "-f", "null", "-"],
                       check=True, capture_output=True, text=True, timeout=240)
    return [round(float(t), 1) for t in re.findall(r"pts_time:([\d.]+)", r.stdout)][:60]


def prepara(n, storia, video):
    pronti = []
    for i, v in enumerate(video, start=1):
        nome = f"s{n}v{i}"
        file = OUT / "fonti-video" / (nome + (Path(urllib.parse.urlparse(v["url"]).path).suffix or ".mp4"))
        try:
            scarica(v["url"], file)
            v["tagli"] = provino(file, v["durata"], OUT / "provini" / f"{nome}.jpg")
        except Exception as exc:
            print(f"   {nome}: {exc}", file=sys.stderr)
            file.unlink(missing_ok=True)
            continue
        pronti.append({"id": nome, "file": str(file.relative_to(ROOT)), "provino": f"out/provini/{nome}.jpg", **v})
    return pronti


def main():
    for cartella in ("fonti-video", "provini"):
        (OUT / cartella).mkdir(parents=True, exist_ok=True)
    storie = raccogli()
    limite = (datetime.now(timezone.utc) - timedelta(days=21)).isoformat()
    storie = [s for s in storie if not s.get("data") or s["data"] >= limite]
    print(f"{len(storie)} pagine ufficiali da esaminare")
    with ThreadPoolExecutor(12) as ex:
        esaminate = list(ex.map(esamina, storie))
    # un video che compare in più pagine è un riempitivo del sito (testata, pubblicità), non la notizia
    volte = Counter(v["url"] for _, video, _ in esaminate for v in video)
    con_video = []
    for storia, video, esito in esaminate:
        propri = [v for v in video if volte[v["url"]] == 1]
        print(f"- {storia['fonte']} | {storia['titolo'][:70]} | {esito}" + (f", {len(propri)} solo suoi" if len(propri) != len(video) else ""))
        if sum(v["durata"] for v in propri) >= 8:
            con_video.append((storia, propri))
    # prima una storia per fonte, poi le seconde e così via: così la scelta è varia
    per_fonte = {}
    for s, v in con_video:
        per_fonte.setdefault(s["fonte"], []).append((s, v))
    scelte = [gruppo[i] for i in range(MAX_STORIE) for gruppo in per_fonte.values() if i < len(gruppo)][:MAX_STORIE]
    with ThreadPoolExecutor(4) as ex:
        pronti = list(ex.map(lambda t: prepara(t[0], *t[1]), enumerate(scelte, start=1)))
    elenco = [{k: s.get(k) for k in ("fonte", "titolo", "link", "data", "sommario")} | {"video": v}
              for (s, _), v in zip(scelte, pronti) if sum(x["durata"] for x in v) >= 8]
    (OUT / "candidati-video.json").write_text(json.dumps(elenco, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{len(elenco)} storie con video pronte in out/candidati-video.json")
    if not elenco:
        sys.exit(3)


if __name__ == "__main__":
    main()
