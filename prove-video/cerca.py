"""Cerca video sul sito delle immagini della NASA e salva titoli, descrizioni e link."""
import json
import urllib.parse
import urllib.request
from pathlib import Path

QUI = Path(__file__).parent


def leggi(url):
    req = urllib.request.Request(url.replace(" ", "%20"), headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=40) as r:
        return r.read()


esito = {}
for q in json.loads((QUI / "ricerche.json").read_text(encoding="utf-8")):
    voci = []
    try:
        d = json.loads(leggi("https://images-api.nasa.gov/search?media_type=video&page_size=12&q=" + urllib.parse.quote(q)))
        for it in d["collection"]["items"]:
            m = it["data"][0]
            v = {"id": m["nasa_id"], "titolo": m["title"], "data": m["date_created"][:10], "testo": m.get("description", "")[:500]}
            try:
                v["file"] = [f for f in json.loads(leggi(it["href"])) if f.endswith(".mp4")]
            except Exception as exc:
                v["errore"] = str(exc)
            voci.append(v)
    except Exception as exc:
        voci = str(exc)
    esito[q] = voci
(QUI / "trovati.json").write_text(json.dumps(esito, ensure_ascii=False, indent=1), encoding="utf-8")
