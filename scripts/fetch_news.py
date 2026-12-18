#!/usr/bin/env python3
"""Legge i feed in config/fonti.json e scrive out/candidati.json con le notizie recenti.
Usa solo la libreria standard."""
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


def leggi_feed(nome, url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (profilo-ig-ai)"})
    with urllib.request.urlopen(req, timeout=20) as r:
        radice = ET.fromstring(r.read())
    voci = []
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
            voci = leggi_feed(f["nome"], f["url"])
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
    trovati = trovati[: cfg["max_candidati"]]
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
