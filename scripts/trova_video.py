#!/usr/bin/env python3
"""Primo passo del giro dei Reel: tiene solo le storie che hanno un video ufficiale scaricabile.

Parte da out/candidati.json (feed), aggiunge le pagine elenco e i lavori di ricerca indicati in config/fonti.json
("video"), apre ogni pagina ufficiale e cerca file video diretti (mp4, webm, mov). Scarica i migliori in out/fonti-video/
e per ognuno prepara un provino: una griglia di fotogrammi con il secondo scritto sopra, da guardare per scegliere le scene.
Scrive out/candidati-video.json. Le storie già proposte nei giri precedenti (viste.json) passano in fondo, così ogni giro
guarda soprattutto cose nuove; quelle che non entrano nel primo gruppo restano in out/riserva.json e si preparano con
"trova_video.py --altre" se nel primo non c'è niente di buono. YouTube, X e Vimeo non si usano: servono file pubblicati sulla pagina ufficiale.
Esce con codice 3 se non trova niente."""
import html
import json
import os
import re
import subprocess
import sys
import time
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
# alcuni siti (research.meta.ai) servono i video da indirizzi senza estensione: ffprobe dirà se sono davvero video
SENZA_ESTENSIONE = re.compile(r"""(?:https?://[\w.-]+)?/media/[\w./-]+/v\d+(?![\w./-])""")
MAX_BYTE = 70_000_000
VIDEO_PER_STORIA = 3
VIDEO_MASSIMI = 7
MAX_STORIE = 10
VISTE = ROOT / "viste.json"
RISERVA = OUT / "riserva.json"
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
    voluta = os.environ.get("STORIA", "").strip().rstrip("/")
    if voluta:   # storia chiesta a mano: va per prima
        storie.append({"titolo": voluta.rsplit("/", 1)[-1], "link": voluta, "data": None, "sommario": "", "fonte": "Storia richiesta", "ufficiale": True})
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
    if not grezzi:
        grezzi = re.findall(r"""<(?:video|source)\b[^>]*\bsrc=["']([^"']+)""", testo, re.I) + SENZA_ESTENSIONE.findall(testo)
    visti, fuori = set(), []
    for u in grezzi:
        u = urllib.parse.urljoin(base, u)
        nome = urllib.parse.urlparse(u).path.rsplit("/", 1)[-1].lower()
        if "." not in nome:   # qui il nome è solo la versione ("v1"): conta tutto l'indirizzo
            nome = urllib.parse.urlparse(u).path.strip("/").replace(".", "-")
        radice = re.sub(r"([-_.](mobile|desktop|small|large|sm|lg|\d{3,4}p?|\d+x\d+))+$", "", nome.rsplit(".", 1)[0])
        if radice not in visti:
            visti.add(radice)
            fuori.append(u)
    return fuori


def misura(file_o_url, tempo=30):
    # stesso nome con cui si leggono le pagine: senza, alcuni siti rifiutano ffprobe
    chi = ["-user_agent", UA["User-Agent"]] if str(file_o_url).startswith("http") else []
    r = subprocess.run(["ffprobe", "-v", "error", *chi, "-select_streams", "v:0", "-show_entries", "stream=width,height:format=duration",
                        "-of", "json", str(file_o_url)], capture_output=True, text=True, timeout=tempo)
    d = json.loads(r.stdout or "{}")
    if not d.get("streams"):
        raise ValueError((r.stderr.strip().splitlines() or ["nessun video dentro"])[-1][-160:])
    s = (d.get("streams") or [{}])[0]
    return int(s.get("width", 0)), int(s.get("height", 0)), float(d.get("format", {}).get("duration", 0) or 0)


def esamina(storia):
    """Trova i file video della pagina e tiene quelli abbastanza grandi e lunghi."""
    try:
        testo, base = leggi(storia["link"])
    except Exception as exc:
        return storia, [], f"pagina non leggibile ({exc})"
    trovati = indirizzi_video(testo, base)
    buoni, piccoli, scarti = [], [], Counter()
    richiesta = storia["fonte"] == "Storia richiesta"
    fine = time.monotonic() + 90   # un sito che risponde a singhiozzo non deve fermare il giro
    for u in trovati[:24 if richiesta else 16]:
        if time.monotonic() > fine:
            scarti["tempo scaduto"] += 1
            break
        try:
            w, h, d = misura(u)
        except Exception as exc:
            scarti[str(exc).replace(u, "...")[-120:]] += 1
            continue
        if min(w, h) >= 540 and 3 <= d <= 900:
            buoni.append({"url": u, "larghezza": w, "altezza": h, "durata": round(d, 1)})
        else:
            scarti[f"{w}x{h}, {d:.0f} s"] += 1
            if richiesta and w >= 640 and h >= 360 and 3 <= d <= 900:
                piccoli.append({"url": u, "larghezza": w, "altezza": h, "durata": round(d, 1)})
        # se i video sono brevi se ne prendono di più, così le scene non si ripetono
        if richiesta:   # qui conviene averli quasi tutti: è già deciso che si racconta questa
            if len(buoni) == 10:
                break
        elif len(buoni) == VIDEO_MASSIMI or (len(buoni) >= VIDEO_PER_STORIA and sum(v["durata"] for v in buoni) >= 60):
            break
    buoni = buoni or piccoli[:10]   # per una storia chiesta a mano ci si accontenta di video piccoli, da usare in 16:9
    perche = "" if buoni or not scarti else " (" + "; ".join(f"{n} volte {k}" for k, n in scarti.most_common(3)) + ")"
    return storia, buoni, f"{len(trovati)} file video, {len(buoni)} adatti{perche}"


def scarica(url, dst):
    fine, dati = time.monotonic() + 90, bytearray()
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
        if int(r.headers.get("Content-Length") or 0) > MAX_BYTE:
            raise ValueError("troppo pesante")
        while pezzo := r.read(200_000):
            dati += pezzo
            if len(dati) > MAX_BYTE:
                raise ValueError("troppo pesante")
            if time.monotonic() > fine:
                raise ValueError("scaricamento troppo lento")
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
                       check=True, capture_output=True, text=True, timeout=120)
    return [round(float(t), 1) for t in re.findall(r"pts_time:([\d.]+)", r.stdout)][:60]


def prepara(n, storia, video):
    pronti, fine = [], time.monotonic() + 300
    for i, v in enumerate(video, start=1):
        if time.monotonic() > fine:
            print(f"   s{n}: tempo scaduto, restano {len(pronti)} video", file=sys.stderr)
            break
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


def sito(link):
    return ".".join(urllib.parse.urlparse(link).netloc.lower().split(".")[-2:])


def in_ordine(con_video):
    """Prima le storie mai proposte, una per fonte alla volta e con i laboratori degli ultimi 3 post in coda; poi le già viste, dalla più vecchia."""
    viste = json.loads(VISTE.read_text(encoding="utf-8")) if VISTE.exists() else {}
    recenti = {sito(p["fonte_url"]) for p in json.loads((ROOT / "posted.json").read_text(encoding="utf-8"))[-3:]}
    turno, nuove, vecchie = Counter(), [], []
    for s, v in con_video:
        if s["fonte"] == "Storia richiesta":
            nuove.append(((-1, False), (s, v)))
        elif s["link"] in viste:
            vecchie.append((viste[s["link"]], (s, v)))
        else:
            nuove.append(((turno[s["fonte"]], sito(s["link"]) in recenti), (s, v)))
            turno[s["fonte"]] += 1
    return [x for _, x in sorted(nuove, key=lambda t: t[0])] + [x for _, x in sorted(vecchie, key=lambda t: t[0])]


def segna_viste(storie):
    oggi = datetime.now(timezone.utc).date()
    viste = json.loads(VISTE.read_text(encoding="utf-8")) if VISTE.exists() else {}
    viste |= {s["link"]: oggi.isoformat() for s in storie}
    limite = (oggi - timedelta(days=60)).isoformat()
    VISTE.write_text(json.dumps({k: d for k, d in viste.items() if d >= limite}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def prepara_gruppo(coda, primo):
    """Scarica i video delle prossime storie, scrive i candidati e mette da parte le altre."""
    scelte, resto = coda[:MAX_STORIE], coda[MAX_STORIE:]
    with ThreadPoolExecutor(4) as ex:
        pronti = list(ex.map(lambda t: prepara(t[0], *t[1]), enumerate(scelte, start=primo)))
    elenco = [{k: s.get(k) for k in ("fonte", "titolo", "link", "data", "sommario")} | {"video": v}
              for (s, _), v in zip(scelte, pronti) if sum(x["durata"] for x in v) >= 8]
    (OUT / "candidati-video.json").write_text(json.dumps(elenco, ensure_ascii=False, indent=2), encoding="utf-8")
    RISERVA.write_text(json.dumps({"primo": primo + len(scelte), "storie": resto}, ensure_ascii=False), encoding="utf-8")
    segna_viste([s for s, _ in scelte])
    print(f"{len(elenco)} storie con video pronte in out/candidati-video.json, {len(resto)} di riserva")
    for s in elenco:
        print(f"   * {s['fonte']} | {s['titolo'][:80]}")
    if not elenco:
        sys.exit(3)


def main():
    for cartella in ("fonti-video", "provini"):
        (OUT / cartella).mkdir(parents=True, exist_ok=True)
    if "--altre" in sys.argv:
        riserva = json.loads(RISERVA.read_text(encoding="utf-8")) if RISERVA.exists() else {"primo": 1, "storie": []}
        return prepara_gruppo(riserva["storie"], riserva["primo"])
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
    if os.environ.get("PROVA") == "true" and os.environ.get("STORIA") and not any(s["fonte"] == "Storia richiesta" for s, _ in con_video):
        print("La storia richiesta non ha video utilizzabili: la prova finisce qui")
        sys.exit(3)
    prepara_gruppo(in_ordine(con_video), 1)


if __name__ == "__main__":
    main()
