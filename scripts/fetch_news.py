#!/usr/bin/env python3
"""Legge i feed in config/fonti.json e scrive out/candidati.json con le notizie recenti.
Usa solo la libreria standard.

I feed con "tipo": "riassunto_x" sono il riassunto quotidiano di AI News (Latent Space): da ogni
numero si prende la sezione "AI Twitter Recap" e ogni punto dell'elenco diventa un candidato a sé,
con il link al post su X. È il modo gratuito di leggere X: l'API ufficiale è a pagamento e i
siti alternativi (Nitter e simili) sono chiusi o richiedono un account."""
import html.parser
import json
import os
import sys
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NS = {"atom": "http://www.w3.org/2005/Atom"}
CONTENT = "{http://purl.org/rss/1.0/modules/content/}encoded"


class RiassuntoX(html.parser.HTMLParser):
    """Estrae i punti principali della sezione "Twitter Recap": titolo in grassetto, testo, link a x.com."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.dentro = False      # siamo nella sezione giusta
        self.titolo_h1 = None    # testo dell'h1 che si sta leggendo
        self.livello_ul = 0
        self.punto = None        # punto di primo livello in costruzione
        self.grassetto = False
        self.punti = []

    def handle_starttag(self, tag, attrs):
        if tag == "h1":
            self.titolo_h1 = ""
            return
        if not self.dentro:
            return
        if tag == "ul":
            self.livello_ul += 1
        elif tag == "li" and self.livello_ul == 1:
            self.punto = {"titolo": "", "testo": "", "link": []}
        elif tag in ("b", "strong") and self.punto is not None and not self.punto["testo"].strip():
            self.grassetto = True
        elif tag == "a" and self.punto is not None:
            href = dict(attrs).get("href") or ""
            if "x.com/" in href or "twitter.com/" in href:
                self.punto["link"].append(href)

    def handle_endtag(self, tag):
        if tag == "h1" and self.titolo_h1 is not None:
            self.dentro = "twitter recap" in self.titolo_h1.lower()
            self.titolo_h1 = None
            return
        if not self.dentro:
            return
        if tag in ("b", "strong"):
            self.grassetto = False
        elif tag == "li" and self.livello_ul == 1 and self.punto is not None:
            self.punti.append(self.punto)
            self.punto = None
        elif tag == "ul":
            self.livello_ul = max(0, self.livello_ul - 1)

    def handle_data(self, data):
        if self.titolo_h1 is not None:
            self.titolo_h1 += data
        elif self.dentro and self.punto is not None:
            self.punto["titolo" if self.grassetto else "testo"] += data


def punti_riassunto_x(html_testo):
    p = RiassuntoX()
    p.feed(html_testo)
    voci = []
    for pt in p.punti:
        titolo = " ".join(pt["titolo"].split()).strip(" :")
        testo = " ".join(pt["testo"].split()).strip(" :")
        if not titolo or not pt["link"]:
            continue  # senza link al post originale non si può verificare
        voci.append({"titolo": titolo, "link": pt["link"][0], "sommario": testo,
                     "altri_link": pt["link"][1:5]})
    return voci


def parse_data(testo):
    if not testo:
        return None
    try:
        d = parsedate_to_datetime(testo)
    except (TypeError, ValueError):
        try:
            d = datetime.fromisoformat(testo.replace("Z", "+00:00"))
        except ValueError:
            return None
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    return d


def leggi_feed(nome, url, tipo=None, max_voci=None):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (profilo-ig-ai)"})
    with urllib.request.urlopen(req, timeout=20) as r:
        radice = ET.fromstring(r.read())
    voci = []
    if tipo == "riassunto_x":
        for it in list(radice.iter("item"))[:2]:  # bastano gli ultimi due numeri
            data = parse_data(it.findtext("pubDate"))
            for v in punti_riassunto_x(it.findtext(CONTENT) or ""):
                v["data"] = data
                v["fonte"] = nome
                voci.append(v)
        return voci[: max_voci or 15]  # che i punti del riassunto non coprano tutti gli altri feed
    for it in radice.iter("item"):  # RSS
        voci.append({
            "titolo": (it.findtext("title") or "").strip(),
            "link": (it.findtext("link") or "").strip(),
            "data": parse_data(it.findtext("pubDate")),
            "sommario": (it.findtext("description") or "").strip(),
        })
    for e in radice.findall("atom:entry", NS):  # Atom
        link = e.find("atom:link", NS)
        voci.append({
            "titolo": (e.findtext("atom:title", default="", namespaces=NS)).strip(),
            "link": link.get("href", "") if link is not None else "",
            "data": parse_data(e.findtext("atom:updated", default="", namespaces=NS)
                               or e.findtext("atom:published", default="", namespaces=NS)),
            "sommario": (e.findtext("atom:summary", default="", namespaces=NS)).strip(),
        })
    for v in voci:
        v["fonte"] = nome
    return voci


def main():
    cfg = json.loads((ROOT / "config" / "fonti.json").read_text(encoding="utf-8"))
    limite = datetime.now(timezone.utc) - timedelta(hours=int(os.environ.get("ORE_MASSIME") or cfg["ore_massime_eta_notizia"]))
    gia_pubblicati = set()
    posted = ROOT / "posted.json"
    if posted.exists():
        gia_pubblicati = {p["fonte_url"] for p in json.loads(posted.read_text(encoding="utf-8"))}

    trovati = []
    for f in cfg["feed"]:
        try:
            voci = leggi_feed(f["nome"], f["url"], f.get("tipo"), f.get("max_voci"))
        except Exception as exc:  # un feed rotto non deve bloccare il resto
            print(f"[salto] {f['nome']}: {exc}", file=sys.stderr)
            continue
        for v in voci:
            if not v["titolo"] or not v["link"] or v["link"] in gia_pubblicati:
                continue
            if v["data"] and v["data"] < limite:
                continue
            trovati.append(v)

    trovati.sort(key=lambda v: v["data"] or datetime.min.replace(tzinfo=timezone.utc), reverse=True)
    trovati = trovati[: int(os.environ.get("MAX_CANDIDATI") or cfg["max_candidati"])]
    for v in trovati:
        v["data"] = v["data"].isoformat() if v["data"] else None
        v["sommario"] = v["sommario"][:600]

    out = ROOT / "out"
    out.mkdir(exist_ok=True)
    (out / "candidati.json").write_text(json.dumps(trovati, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{len(trovati)} candidati salvati in out/candidati.json")
    if not trovati:
        sys.exit(3)  # nessuna notizia: il workflow si ferma senza errori


if __name__ == "__main__":
    main()
