#!/usr/bin/env python3
"""Legge out/post.json (e la foto out/foto.jpg, se c'è), compila templates/post.html e salva out/post.jpg (1080x1350, formato 4:5).
Uso: python scripts/render.py [post.json] [post.jpg] [variante] [foto]
La variante (chiara, arancio, scura) ruota ogni giorno, oppure si forza con il campo "variante" del post o con il terzo argomento.
Senza foto, lo sfondo è la faccia di Quadro al vivo su fondo arancio (niente griglie di quadratini)."""
import html
import json
import random
import re
import sys
from datetime import date
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
MESI = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio",
        "agosto", "settembre", "ottobre", "novembre", "dicembre"]
UMORI = ["neutro", "sorpreso", "scettico", "pensieroso", "contento", "in_panico", "sollevato"]


def personaggio_svg(umore, col):
    """La mascotte: solo quadrati e rettangoli, 120x120. col = {"corpo", "occhi", "tratti"} (colori esadecimali)."""
    corpo, occhi_c, tratti = col["corpo"], col["occhi"], col["tratti"]
    occhi = (f'<rect x="24" y="34" width="26" height="26" fill="{occhi_c}"/>'
             f'<rect x="70" y="34" width="26" height="26" fill="{occhi_c}"/>')
    pupille = {"neutro": (31, 41, 77, 41), "sorpreso": (31, 41, 77, 41), "scettico": (39, 41, 85, 41),
               "pensieroso": (37, 35, 83, 35), "contento": (31, 41, 77, 41),
               "in_panico": (35, 45, 81, 45), "sollevato": (31, 41, 77, 41)}[umore]
    px1, py1, px2, py2 = pupille
    dim = {"sorpreso": 14, "in_panico": 6}.get(umore, 12)
    off = {"sorpreso": -1, "in_panico": 3}.get(umore, 0)
    pup = (f'<rect x="{px1+off}" y="{py1+off}" width="{dim}" height="{dim}" fill="{tratti}"/>'
           f'<rect x="{px2+off}" y="{py2+off}" width="{dim}" height="{dim}" fill="{tratti}"/>')
    bocca = {
        "neutro": f'<rect x="40" y="86" width="40" height="6" fill="{tratti}"/>',
        "sorpreso": f'<rect x="50" y="78" width="20" height="20" fill="{tratti}"/>',
        "scettico": f'<rect x="52" y="88" width="34" height="6" fill="{tratti}"/>',
        "pensieroso": f'<rect x="52" y="88" width="20" height="6" fill="{tratti}"/>',
        "contento": (f'<rect x="40" y="88" width="40" height="6" fill="{tratti}"/>'
                     f'<rect x="34" y="82" width="6" height="6" fill="{tratti}"/><rect x="80" y="82" width="6" height="6" fill="{tratti}"/>'),
        "in_panico": (f'<rect x="38" y="82" width="12" height="6" fill="{tratti}"/><rect x="50" y="88" width="12" height="6" fill="{tratti}"/>'
                      f'<rect x="62" y="82" width="12" height="6" fill="{tratti}"/><rect x="74" y="88" width="12" height="6" fill="{tratti}"/>'),
        "sollevato": (f'<rect x="44" y="84" width="32" height="6" fill="{tratti}"/>'
                      f'<rect x="38" y="78" width="6" height="6" fill="{tratti}"/><rect x="76" y="78" width="6" height="6" fill="{tratti}"/>'),
    }[umore]
    extra = ""
    if umore == "scettico":
        extra = f'<rect x="68" y="22" width="30" height="6" fill="{tratti}" transform="rotate(-10 83 25)"/>'
    if umore == "in_panico":
        extra = (f'<rect x="100" y="30" width="8" height="12" fill="{occhi_c}"/><rect x="104" y="48" width="6" height="10" fill="{occhi_c}"/>'
                 f'<rect x="10" y="28" width="6" height="10" fill="{occhi_c}"/>')
    if umore == "pensieroso":
        extra = f'<rect x="88" y="14" width="6" height="6" fill="{occhi_c}"/><rect x="98" y="4" width="12" height="12" fill="{occhi_c}"/>'
    if umore == "sollevato":
        occhi = (f'<rect x="24" y="46" width="26" height="6" fill="{occhi_c}"/>'
                 f'<rect x="70" y="46" width="26" height="6" fill="{occhi_c}"/>')
        pup = ""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120"><rect width="120" height="120" fill="{corpo}"/>'
            f'{occhi}{pup}{bocca}{extra}</svg>')


def dimensione_titolo(testo):
    n = len(testo)
    if n <= 35:
        return 82
    if n <= 55:
        return 72
    return 62


def scegli_variante(post, brand, forzata=None):
    if forzata:
        return forzata
    if post.get("variante") in brand["varianti"]:
        return post["variante"]
    rot = brand["rotazione"]
    return rot[date.today().toordinal() % len(rot)]


def titolo_token(titolo):
    """Spezza il titolo in parole; quelle tra *asterischi* sono marcate come evidenziate."""
    token = []
    for i, parte in enumerate(titolo.split("*")):
        parole = parte.split()
        # la punteggiatura attaccata all'asterisco chiuso ("*abbandonata*. L'ha") resta con la parola prima,
        # altrimenti finirebbe da sola a inizio riga
        if token and parole and parte[:1] not in (" ", ""):
            p0 = parole[0]
            n = len(p0) - len(p0.lstrip(".,;:!?»)"))
            if n:
                token[-1]["w"] += p0[:n]
                parole[0] = p0[n:]
                if not parole[0]:
                    parole.pop(0)
        token += [{"w": w, "h": i % 2 == 1} for w in parole]
    return token


def titolo_html(titolo):
    """Le parole tra *asterischi* diventano evidenziate (blocco arancio)."""
    esc = html.escape(titolo)
    return re.sub(r"\*(.+?)\*", r"<mark>\1</mark>", esc)


def hex_a_float(h):
    h = h.lstrip("#")
    return [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]


def pattern_svg(colori, seme, w=1080, h=1080, lato=120):
    """Sfondo di riserva senza foto: griglia di quadrati nei colori del brand."""
    rnd = random.Random(seme)
    celle = []
    for r in range(h // lato + 1):
        for c in range(w // lato + 1):
            col = rnd.choices(colori, weights=[5, 3, 2, 1][:len(colori)])[0]
            celle.append(f'<rect x="{c*lato}" y="{r*lato}" width="{lato}" height="{lato}" fill="{col}"/>')
    # qualche quadrato grande in evidenza
    for _ in range(3):
        k = rnd.choice([2, 3])
        x, y = rnd.randrange(0, w // lato - k) * lato, rnd.randrange(0, 4) * lato
        celle.append(f'<rect x="{x}" y="{y}" width="{k*lato}" height="{k*lato}" fill="{rnd.choice(colori[1:])}" opacity=".9"/>')
    return f'<svg class="pattern" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" preserveAspectRatio="xMidYMid slice">{"".join(celle)}</svg>'


def colori(brand, nome_variante):
    pal, v = brand["palette"], brand["varianti"][nome_variante]
    c = lambda n: pal.get(n, n)
    mappa = {
        "LOGO_BG": "logo_bg", "LOGO_FG": "logo_fg", "TITOLO_BG": "titolo_bg", "TITOLO_FG": "titolo_fg",
        "EVIDENZIA_BG": "evidenzia_bg", "EVIDENZIA_FG": "evidenzia_fg", "SOTTO_BG": "sotto_bg", "SOTTO_FG": "sotto_fg",
        "COMMENTO_BG": "commento_bg", "COMMENTO_FG": "commento_fg", "MARCATORE": "marcatore",
        "FONTE_BG": "fonte_bg", "FONTE_FG": "fonte_fg", "BORDO": "bordo",
    }
    return {k: c(v[x]) for k, x in mappa.items()}, {k: c(x) for k, x in v["mascotte"].items()}


def compila(post, brand, nome_variante, foto=None):
    col, masc = colori(brand, nome_variante)
    v, pal = brand["varianti"][nome_variante], brand["palette"]
    scuro, chiaro = (hex_a_float(pal.get(x, x)) for x in v["duotone"])
    valori = dict(col)
    if foto and Path(foto).exists():
        sfondo = f'<img src="{Path(foto).resolve().as_uri()}">'
    else:
        # faccia di Quadro al vivo su arancio, come nel post fisso: occupa la parte alta, il titolo resta sotto
        faccia = personaggio_svg(post.get("umore") if post.get("umore") in UMORI else "neutro",
                                 {"corpo": pal["arancio"], "occhi": pal["beige"], "tratti": pal["nero"]})
        faccia = faccia.replace('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120">',
                                '<svg xmlns="http://www.w3.org/2000/svg" viewBox="-8 -2 136 136" preserveAspectRatio="xMidYMin meet" style="position:absolute;left:0;top:90px;width:100%;height:860px">')
        sfondo = f'<div style="position:absolute;inset:0;background:{pal["arancio"]}">{faccia}</div>'
    senza_ast = post["titolo"].replace("*", "")
    valori.update({
        "FONT": brand["font"],
        "W": str(brand["formato"]["larghezza"]),
        "H": str(brand["formato"]["altezza"]),
        "LOGO_EV": html.escape(brand["logotipo"]["evidenziato"]),
        "LOGO_RS": html.escape(brand["logotipo"]["resto"]),
        "TOKENS": json.dumps(titolo_token(post["titolo"]), ensure_ascii=False),
        "CORPO": html.escape(post["corpo"]),
        "FONTE": html.escape(post["fonte_nome"]),
        "HANDLE": html.escape(brand["handle"]),
        "DIM_TITOLO": str(dimensione_titolo(senza_ast)),
        "COMMENTO": html.escape(post["commento"]),
        "PERSONAGGIO": personaggio_svg(post["umore"], masc),
        "SFONDO": sfondo,
        "SCORRI": "&rarr;" if post.get("formato") == "carosello" else "",
        "CLASSE_SFONDO": " foto" if foto and Path(foto).exists() else "",
        # il contorno del fumetto è dello stesso colore del fondo arancio: lì si toglie, se no il box sembra rientrare di 2 pixel
        "BORDO_COMMENTO": "0" if (nome_variante == "arancio" and not foto) else "4",
        "DUO_R": f"{scuro[0]:.3f} {chiaro[0]:.3f}",
        "DUO_G": f"{scuro[1]:.3f} {chiaro[1]:.3f}",
        "DUO_B": f"{scuro[2]:.3f} {chiaro[2]:.3f}",
    })
    testo = (ROOT / "templates" / "post.html").read_text(encoding="utf-8")
    for k, val in valori.items():
        testo = testo.replace("{{" + k + "}}", val)
    return testo


GRAFICA = ("arancio", "nero", "nero", "beige", "beige")  # slide grafica: fondo arancio
SFONDI = [("nero", "beige", "arancio", "nero", "arancio"), ("beige", "nero", "arancio", "nero", "arancio")]  # sfondo, testo, accento, testo su accento, evidenziato


def titolo_slide_html(titolo):
    parti = titolo.split("*")
    corpo = "".join(f'<span class="h">{html.escape(p)}</span>' if i % 2 else html.escape(p) for i, p in enumerate(parti))
    return corpo.replace("AIuto", '<span class="ai">AIuto</span>')


def dimensione_slide(senza_ast):
    n = len(senza_ast)
    return 104 if n <= 20 else 88 if n <= 32 else 74


def compila_slide(brand, k, titolo, testo="", umore="neutro", commento="", conta="", numero=None, chiusura=False, fonte="", anteprima=None, tipo="testo"):
    pal = brand["palette"]
    bg, fg, acc, acc_fg, hl = (pal[x] for x in (GRAFICA if tipo == "grafica" else SFONDI[k % 2]))
    _, masc = colori(brand, "arancio")
    valori = {
        "BG": bg, "FG": fg, "ACC": acc, "ACC_FG": acc_fg, "HL": hl,
        "FONT": brand["font"], "W": str(brand["formato"]["larghezza"]), "H": str(brand["formato"]["altezza"]),
        "LOGO_EV": html.escape(brand["logotipo"]["evidenziato"]), "LOGO_RS": html.escape(brand["logotipo"]["resto"]),
        "CONTA": html.escape(conta),
        "NUM_HTML": f'<div class="num">{numero:02d}</div>' if numero else "",
        "CLASSE_TITOLO": "" if numero else " senza-num",
        "TITOLO": titolo_slide_html(titolo).replace("\n", "<br>"),
        "DIM_TITOLO": str(dimensione_slide(titolo.replace("*", ""))),
        "TESTO_HTML": f'<p class="testo">{html.escape(testo).replace(chr(10), "<br>")}</p>' if testo else "",
        "CHIUSURA_HTML": (f'<div class="fonte"><span>Fonte:</span> {html.escape(fonte)}</div><div class="handle">{html.escape(brand["handle"])}</div>' if chiusura else ""),
        "COMMENTO": html.escape(commento),
        "MASC": "240" if chiusura else "110",
        "MASC_DISP": "block" if (commento or tipo == "grafica") else "none",  # la mascotte compare solo dove ha un commento da fare (mai nella chiusura)
        "PERSONAGGIO": personaggio_svg(umore if umore in UMORI else "neutro", masc),
        "CLASSE_SLIDE": "s-" + tipo,
        "ANTEPRIMA_HTML": (f'<div class="anteprima{" senza-play" if len(anteprima) > 2 and anteprima[2] else ""}"><img src="{Path(anteprima[0]).resolve().as_uri()}"><div class="play"><i></i></div></div>'
                           f'<div class="dove">{html.escape(anteprima[1])}</div>' if anteprima else ""),
    }
    pagina = (ROOT / "templates" / "slide.html").read_text(encoding="utf-8")
    for key, val in valori.items():
        pagina = pagina.replace("{{" + key + "}}", val)
    return pagina


def problemi(post):
    """Elenca i campi fuori misura, in una forma che si può passare a Claude per correggerli."""
    out = []
    def lung(nome, testo, mx, ast=False):
        n = len((testo or "").replace("*", "") if ast else (testo or ""))
        if n > mx:
            out.append(f"{nome}: {n} caratteri, massimo {mx}")
    lung("titolo", post.get("titolo"), 70, True)
    lung("corpo", post.get("corpo"), 120)
    lung("commento", post.get("commento"), 40)
    lung("video_titolo", post.get("video_titolo"), 50, True)
    if post.get("umore") not in UMORI:
        out.append(f"umore non valido: {post.get('umore')}")
    if post.get("formato") == "carosello":
        slide = post.get("slide") or []
        if not 2 <= len(slide) <= 6:
            out.append(f"il carosello ha {len(slide)} slide interne, ne servono da 2 a 6")
        for i, s in enumerate(slide, 1):
            lung(f"slide {i} titolo", s.get("titolo"), 50, True)
            lung(f"slide {i} testo", s.get("testo"), 220)
            lung(f"slide {i} commento", s.get("commento"), 40)
    return out


def controlla(post):
    p = problemi(post)
    if p:
        sys.exit("Testi troppo lunghi, il post non viene generato:\n- " + "\n- ".join(p))


def componi_video(cornice, clip, dst):
    """Mette lo spezzone nel riquadro verde della cornice (trovato leggendo i pixel) e salva un mp4 1080x1350 senza audio."""
    import subprocess
    from PIL import Image
    im = Image.open(cornice).convert("RGB")
    w, h = im.size
    px = im.load()
    verdi = [(x, y) for y in range(0, h, 2) for x in range(0, w, 2) if px[x, y][1] > 200 and px[x, y][0] < 60 and px[x, y][2] < 60]
    if not verdi:
        raise RuntimeError("riquadro del video non trovato")
    # il campionamento è a passo 2: allargo di 2 pixel per lato così il verde non resta sui bordi
    x0, y0 = max(min(p[0] for p in verdi) - 2, 0), max(min(p[1] for p in verdi) - 2, 0)
    x1, y1 = min(max(p[0] for p in verdi) + 4, w), min(max(p[1] for p in verdi) + 4, h)
    bw, bh = (x1 - x0) // 2 * 2, (y1 - y0) // 2 * 2
    filtro = (f"[1:v]scale={bw}:{bh}:force_original_aspect_ratio=increase,crop={bw}:{bh},setsar=1[v];"
              f"[0:v][v]overlay={x0}:{y0}:shortest=1,fps=30,format=yuv420p[out]")
    subprocess.run(["ffmpeg", "-y", "-loop", "1", "-i", str(cornice), "-i", str(clip), "-filter_complex", filtro, "-map", "[out]",
                    "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-movflags", "+faststart", str(dst)],
                   check=True, capture_output=True)


def scatta(lavori, w, h):
    """lavori = [(codice html, percorso png)]. Una sola apertura del browser per tutte le slide."""
    with sync_playwright() as p:
        chrome = Path("/usr/bin/google-chrome")
        browser = p.chromium.launch(executable_path=str(chrome)) if chrome.exists() else p.chromium.launch()
        pg = browser.new_page(viewport={"width": w, "height": h})
        for n, (codice, dst) in enumerate(lavori):
            pagina = ROOT / "out" / f"_pagina{n}.html"
            pagina.write_text(codice, encoding="utf-8")
            pg.goto(pagina.as_uri())
            pg.wait_for_selector("body[data-pronto]", state="attached", timeout=15000)
            pg.wait_for_timeout(300)
            # Instagram accetta solo JPEG per le immagini: .jpg -> jpeg di alta qualità, altrimenti png
            jpeg = Path(dst).suffix.lower() in (".jpg", ".jpeg")
            pg.screenshot(path=str(dst), clip={"x": 0, "y": 0, "width": w, "height": h}, **({"type": "jpeg", "quality": 92} if jpeg else {}))
            pagina.unlink(missing_ok=True)
        browser.close()



def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--controlla":
        p = problemi(json.loads((ROOT / "out" / "post.json").read_text(encoding="utf-8")))
        print("\n".join(p))
        sys.exit(1 if p else 0)
    src = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "out" / "post.json"
    dst = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "out" / "post.jpg"
    forzata = sys.argv[3] if len(sys.argv) > 3 and sys.argv[3] != "-" else None
    foto = Path(sys.argv[4]) if len(sys.argv) > 4 else ROOT / "out" / "foto.jpg"
    post = json.loads(src.read_text(encoding="utf-8"))
    brand = json.loads((ROOT / "config" / "brand.json").read_text(encoding="utf-8"))
    controlla(post)

    variante = scegli_variante(post, brand, forzata)
    lavori = [(compila(post, brand, variante, foto), dst)]
    media = [{"tipo": "immagine", "file": dst.name}]
    if post.get("formato") == "carosello":
        slide = post["slide"]
        # seconda slide facoltativa: lo spezzone video o il fotogramma preparati da fetch_video.py
        video = dst.parent / "video.mp4"
        fotogramma = dst.parent / "fotogramma.jpg"
        clip = dst.parent / "video-clip.mp4"
        extra = 1 if (video.exists() or fotogramma.exists() or clip.exists()) else 0
        tot = len(slide) + 2 + extra
        clip = dst.parent / "video-clip.mp4"
        if clip.exists():
            # cornice come le altre slide (titolo e credito), il video va nel riquadro 16:9
            info = post.get("video_esterno") or {}
            dove = info.get("credito") or f"Video: {post['fonte_nome']}"
            segnaposto = dst.parent / "_segnaposto.png"
            from PIL import Image
            Image.new("RGB", (16, 9), (0, 255, 0)).save(segnaposto)
            cornice = dst.parent / "_cornice-video.png"
            scatta([(compila_slide(brand, 0, post.get("video_titolo") or "Guarda la *demo*", "", conta=f"2/{tot}",
                                   anteprima=(segnaposto, dove, True)), cornice)],
                   brand["formato"]["larghezza"], brand["formato"]["altezza"])
            componi_video(cornice, clip, video)
            media.append({"tipo": "video", "file": video.name})
        elif video.exists():
            media.append({"tipo": "video", "file": video.name})
        elif fotogramma.exists():
            info = post.get("video_esterno") or {}
            dove = f"Il video è sul canale {info.get('dove', 'YouTube')} di {info.get('fonte', post['fonte_nome'])}"
            lavori.append((compila_slide(brand, 0, post.get("video_titolo") or "Guarda la *demo*", "", conta=f"2/{tot}",
                                         anteprima=(fotogramma, dove)), dst.with_name("slide-video.jpg")))
            media.append({"tipo": "immagine", "file": "slide-video.jpg"})
        # alterna testo, foto e grafica: mai due slide di solo testo di fila
        foto_extra = sorted(dst.parent.glob("extra-*.jpg"))
        prec = "visivo" if extra else "testo"
        ultimo_visivo = None
        for i, s in enumerate(slide, start=1):
            tipo = s.get("tipo")
            if tipo == "foto" and not foto_extra:
                tipo = None
            if not tipo:
                if prec != "testo":
                    tipo = "testo"
                elif s.get("commento") and ultimo_visivo != "grafica":
                    tipo = "grafica"
                elif foto_extra:
                    tipo = "foto"
                elif s.get("commento"):
                    tipo = "grafica"
                else:
                    tipo = "testo"
            ant = None
            if tipo == "foto":
                img = foto_extra.pop(0)
                ant = (img, s.get("credito_immagine") or f"Immagine: {post['fonte_nome']}", True)
            nome = f"slide-{i + 1}.jpg"
            lavori.append((compila_slide(brand, i, s["titolo"], s["testo"], s.get("umore", "neutro"), s.get("commento", ""),
                                         conta=f"{i + 1 + extra}/{tot}", anteprima=ant, tipo=tipo), dst.with_name(nome)))  # niente numero grande: basta il contatore in alto
            prec = "testo" if tipo == "testo" else "visivo"
            ultimo_visivo = tipo if tipo != "testo" else ultimo_visivo
            media.append({"tipo": "immagine", "file": nome})
        nome = f"slide-{tot}.jpg"
        lavori.append((compila_slide(brand, len(slide) + 1, "Ti è stato utile?\n*Salvalo* e segui AIuto.", "Le novità sull'IA,\nspiegate chiare.",
                                     "contento", "", conta=f"{tot}/{tot}", chiusura=True, fonte=post["fonte_nome"]), dst.with_name(nome)))
        media.append({"tipo": "immagine", "file": nome})
    scatta(lavori, brand["formato"]["larghezza"], brand["formato"]["altezza"])
    (dst.parent / "media.json").write_text(json.dumps(media, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Salvate {len(lavori)} immagini in {dst.parent} (variante: {variante}, foto: {'si' if foto.exists() else 'no, Quadro al vivo'})")


if __name__ == "__main__":
    main()
