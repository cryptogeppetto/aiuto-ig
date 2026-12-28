"""Prova delle voci italiane gratuite: legge prove-voce/testi.json e scrive un wav per voce."""
import json
from pathlib import Path

import numpy as np
import soundfile as sf
from kokoro import KPipeline

qui = Path(__file__).parent
(qui / "out").mkdir(exist_ok=True)
tubo = KPipeline(lang_code="i")
for nome, t in json.loads((qui / "testi.json").read_text(encoding="utf-8")).items():
    for voce in t["voci"]:
        parti, tempi, inizio = [], [], 0.0
        for frase in t["frasi"]:
            audio = np.concatenate([np.asarray(a) for _, _, a in tubo(frase, voice=voce, speed=t.get("velocita", 1.05))])
            tempi.append({"inizio": round(inizio, 3), "durata": round(len(audio) / 24000, 3)})
            pausa = np.zeros(int(24000 * 0.18), dtype=audio.dtype)
            parti += [audio, pausa]
            inizio += (len(audio) + len(pausa)) / 24000
        sf.write(qui / "out" / f"{nome}-{voce}.flac", np.concatenate(parti), 24000)
        (qui / "out" / f"{nome}-{voce}.json").write_text(json.dumps(tempi), encoding="utf-8")
