#!/usr/bin/env python3
"""Compone la colonna sonora di un Reel: musica originale calcolata nota per nota, quindi senza diritti di nessuno e senza costi.

Quattro stili ("musica" in out/post.json): curiosa, sognante, giocosa, elettrica. Gli stessi dati danno sempre lo stesso
brano, titoli diversi danno melodie diverse. A ogni cambio di cartello c'è un soffio leggero, poi Quadro "parla" con
qualche nota breve che segue il suo umore. Serve solo numpy.

Prova a mano: python scripts/musica.py sognante 30 prova.wav"""
import sys
import wave
import zlib

import numpy as np

SR = 48000
# accordi scritti a mano (note MIDI), una battuta ciascuno; bassi a parte. "scala" serve a melodia e voce di Quadro.
STILI = {
    "curiosa": {"bpm": 100, "accordi": [(53, 57, 60, 64), (55, 59, 62, 64), (52, 55, 59, 62), (57, 60, 64, 67)], "bassi": [41, 43, 40, 45],
                "scala": [69, 72, 74, 76, 79, 81], "batteria": "morbida", "tappeto": 0.5, "melodia": 0.9},
    "sognante": {"bpm": 84, "accordi": [(54, 58, 61, 65), (53, 56, 60, 63), (51, 54, 58, 61), (56, 60, 63, 66)], "bassi": [42, 41, 39, 44],
                 "scala": [68, 70, 73, 75, 77, 80], "batteria": "leggera", "tappeto": 1.0, "melodia": 0.75},
    "giocosa": {"bpm": 112, "accordi": [(52, 55, 59, 60), (55, 57, 60, 64), (53, 57, 60, 62), (53, 55, 59, 62)], "bassi": [36, 45, 38, 43],
                "scala": [67, 69, 72, 74, 76, 79], "batteria": "saltellante", "tappeto": 0.25, "melodia": 1.0},
    "elettrica": {"bpm": 118, "accordi": [(57, 60, 64, 71), (53, 57, 60, 64), (55, 60, 64, 67), (55, 59, 62, 69)], "bassi": [45, 41, 36, 43],
                  "scala": [69, 71, 72, 76, 79, 81], "batteria": "dritta", "tappeto": 0.7, "melodia": 0.8},
}
# ritmi della melodia, in sedicesimi dall'inizio della battuta
RITMI = [(0, 3, 6, 10), (0, 4, 7, 12), (2, 6, 8, 14), (0, 3, 8, 11, 14), (4, 6, 10)]
# come si muove la voce di Quadro, in gradi della scala
VOCI = {"sorpreso": (0, 1, 3, 5), "contento": (2, 4, 3, 5), "scettico": (3, 3, 1, 0), "pensieroso": (2, 1, 2, 1),
        "in_panico": (5, 3, 5, 3), "sollevato": (4, 3, 2, 2), "neutro": (2, 2, 3, 2)}


def hz(nota):
    return 440.0 * 2 ** ((nota - 69) / 12)


def tempo(durata):
    return np.arange(int(durata * SR)) / SR


def inviluppo(n, attacco, coda):
    e = np.ones(n)
    a, c = min(n, int(attacco * SR)), min(n, int(coda * SR))
    if a:
        e[:a] = np.linspace(0, 1, a)
    if c:
        e[-c:] *= np.linspace(1, 0, c)
    return e


def filtra(x, basso=None, alto=None):
    """Filtro morbido in frequenza: tiene da "alto" (passa alto) a "basso" (passa basso)."""
    f = np.fft.rfftfreq(len(x), 1 / SR)
    g = np.ones_like(f)
    if basso:
        g /= np.sqrt(1 + (f / basso) ** 4)
    if alto:
        g *= (f / alto) ** 2 / np.sqrt(1 + (f / alto) ** 4)
    return np.fft.irfft(np.fft.rfft(x) * g, len(x))


def piano(nota, durata, forza=1.0):
    """Piano elettrico: una sinusoide che ne modula un'altra."""
    t, f = tempo(durata + 0.5), hz(nota)
    corpo = np.sin(2 * np.pi * f * t + 1.1 * forza * np.exp(-t * 4) * np.sin(2 * np.pi * f * t))
    campana = 0.12 * np.sin(2 * np.pi * f * 4 * t) * np.exp(-t * 14)
    return forza * (corpo * np.exp(-t * 1.5) + campana) * inviluppo(len(t), 0.004, 0.45)


def pizzico(nota, durata, forza=1.0):
    t, f = tempo(durata), hz(nota)
    onda = sum(np.sin(2 * np.pi * f * k * t) * np.exp(-t * (5 + 3 * k)) / k ** 1.6 for k in (1, 2, 3, 5))
    return forza * onda * inviluppo(len(t), 0.003, 0.05)


def tappeto(note, durata):
    t = tempo(durata + 0.6)
    x = np.zeros((2, len(t)))
    for i, n in enumerate(note):
        for lato, stacco in ((0, -0.06), (1, 0.06)):
            f = hz(n + stacco)
            x[lato] += sum(np.sin(2 * np.pi * f * k * t + i + k) / k ** 1.9 for k in range(1, 7))
    return x * inviluppo(len(t), 0.35, 0.6) / len(note)


def basso(nota, durata, forza=1.0):
    t, f = tempo(durata), hz(nota)
    return forza * np.tanh(1.4 * (np.sin(2 * np.pi * f * t) + 0.42 * np.sin(4 * np.pi * f * t))) * np.exp(-t * 1.2) * inviluppo(len(t), 0.006, 0.06)


def cassa():
    t = tempo(0.28)
    return np.sin(2 * np.pi * (48 * t + 90 / 38 * (1 - np.exp(-38 * t)))) * np.exp(-t * 13) * inviluppo(len(t), 0.001, 0.05)


def rullante(caso):
    t = tempo(0.2)
    return (0.75 * filtra(caso.standard_normal(len(t)), 7500, 1400) * np.exp(-t * 24) + 0.35 * np.sin(2 * np.pi * 185 * t) * np.exp(-t * 28)) * inviluppo(len(t), 0.001, 0.03)


def piattino(caso, lungo=False):
    t = tempo(0.16 if lungo else 0.05)
    return filtra(caso.standard_normal(len(t)), 14000, 7500) * np.exp(-t * (26 if lungo else 75)) * inviluppo(len(t), 0.001, 0.01)


def soffio(caso):
    """Un fruscio che sale e si spegne: accompagna il cambio di cartello."""
    t = tempo(0.5)
    return filtra(caso.standard_normal(len(t)), 3200, 700) * np.where(t < 0.3, (t / 0.3) ** 2.5, np.exp(-(t - 0.3) * 22)) * inviluppo(len(t), 0.01, 0.05)


def voce(commento, umore, scala, caso):
    """Quadro che parla: note brevi con un timbro squadrato e addolcito, una ogni paio di lettere circa."""
    quante = int(np.clip(round(len(commento) / 4.5), 3, 8))
    giro, passo = VOCI.get(umore, VOCI["neutro"]), 0.085
    x = np.zeros(int((quante * passo * 1.25 + 0.2) * SR))
    for i in range(quante):
        grado = giro[min(len(giro) - 1, int(i * len(giro) / quante))]
        t, f = tempo(0.075), hz(scala[grado])
        f = f * (1 + 0.03 * np.exp(-t * 60))
        fase = 2 * np.pi * np.cumsum(f) / SR
        nota = sum(np.sin(k * fase) / k for k in (1, 3, 5)) * np.exp(-t * 12) * inviluppo(len(t), 0.003, 0.02)
        a = int((i * passo + (0.06 if i > quante // 2 else 0) + caso.uniform(0, 0.012)) * SR)
        x[a:a + len(nota)] += nota
    return x


class Pista:
    """Traccia stereo su cui si appoggiano i suoni."""

    def __init__(self, durata):
        self.x = np.zeros((2, int((durata + 3) * SR)))

    def metti(self, suono, quando, volume=1.0, lato=0.0):
        a = int(max(0, quando) * SR)
        if suono.ndim == 1:
            suono = np.vstack([suono * np.sqrt((1 - lato) / 2), suono * np.sqrt((1 + lato) / 2)]) * 1.414
        n = min(suono.shape[1], self.x.shape[1] - a)
        if n > 0:
            self.x[:, a:a + n] += volume * suono[:, :n]


def riverbero(x, caso, secondi=1.6):
    n = int(secondi * SR)
    t = np.arange(n) / SR
    uscita = np.empty_like(x)
    m = x.shape[1] + n
    for c in range(2):
        eco = filtra(caso.standard_normal(n), 5200, 250) * np.exp(-t * 4.2) * np.minimum(1, t / 0.012)
        eco /= np.sqrt(np.sum(eco ** 2))
        uscita[c] = np.fft.irfft(np.fft.rfft(x[c], m) * np.fft.rfft(eco, m), m)[: x.shape[1]]
    return uscita


def componi(stile, durata, cambi=(), battute_quadro=(), seme="AIuto", tracce=None, solo_effetti=False):
    """cambi: secondi in cui cambia cartello. battute_quadro: (secondo, commento, umore). Restituisce un array 2 x campioni."""
    s = STILI[stile]
    caso = np.random.default_rng(zlib.crc32(f"{stile}|{seme}".encode()))
    # il tempo si aggiusta di poco, così il brano finisce su una battuta intera prima dell'accordo finale
    battute = max(4, round((durata - 1.6) / (240 / s["bpm"])))
    batt = (durata - 1.6) / battute
    sed = batt / 16
    armonia, ritmo, melodia, extra = (Pista(durata) for _ in range(4))
    schiaccia = np.ones(armonia.x.shape[1])
    motivo = [(r, int(caso.integers(0, len(s["scala"])))) for r in RITMI[caso.integers(len(RITMI))]]
    risposta = [(r, int(caso.integers(0, len(s["scala"])))) for r in RITMI[caso.integers(len(RITMI))]]

    def colpo_cassa(quando, volume):
        ritmo.metti(cassa(), quando, 0.68 * volume)
        a = int(quando * SR)
        t = np.arange(min(int(0.28 * SR), len(schiaccia) - a)) / SR
        schiaccia[a:a + len(t)] = np.minimum(schiaccia[a:a + len(t)], 1 - 0.45 * np.exp(-t * 11))

    for b in range(battute):
        t0, acc, bas = b * batt, s["accordi"][b % 4], s["bassi"][b % 4]
        # si parte leggeri, poi entra il ritmo; a due terzi una battuta di respiro, e l'ultima si svuota
        respiro = battute >= 8 and b == battute * 2 // 3
        pieno = 1 <= b < battute - 1 and not respiro
        corpo = 1.0 if pieno else 0.72
        if s["tappeto"]:
            armonia.metti(tappeto(acc, batt), t0, 0.16 * s["tappeto"] * (1.25 if respiro else corpo))
        for quando, forza in (((0, 1.0), (6, 0.6), (10, 0.75)) if stile != "sognante" else ((0, 0.9), (8, 0.55))):
            for i, n in enumerate(acc):
                armonia.metti(piano(n, 4 * sed, forza), t0 + quando * sed + i * 0.008, 0.11 * corpo, (i - 1.5) * 0.25)
        for quando, lung, forza in (((0, 5, 1.0), (6, 2, 0.7), (10, 4, 0.85)) if stile != "sognante" else ((0, 10, 0.9),)):
            ritmo.metti(basso(bas if quando != 10 else bas + (12 if stile in ("giocosa", "elettrica") else 7), lung * sed, forza), t0 + quando * sed, 0.165 * corpo)
        # batteria
        if s["batteria"] == "dritta" and pieno:
            for q in (0, 4, 8, 12):
                colpo_cassa(t0 + q * sed, 0.62)
                ritmo.metti(piattino(caso, True), t0 + (q + 2) * sed, 0.07, 0.2)
        elif s["batteria"] in ("morbida", "saltellante") and b >= 1 and not respiro:
            for q in ((0, 7, 10) if s["batteria"] == "morbida" else (0, 6, 8)):
                colpo_cassa(t0 + q * sed, 0.6 if q == 0 else 0.42)
        elif s["batteria"] == "leggera" and pieno:
            colpo_cassa(t0, 0.42)
        if pieno and s["batteria"] != "leggera":
            for q in (4, 12):
                ritmo.metti(rullante(caso), t0 + q * sed, 0.27)
            for q in range(0, 16, 2 if s["batteria"] != "saltellante" else 1):
                ritardo = 0.18 * sed if q % 4 == 2 else 0
                ritmo.metti(piattino(caso), t0 + q * sed + ritardo, (0.07 if q % 4 else 0.045) * caso.uniform(0.7, 1.1), 0.25)
        elif pieno:
            for q in (4, 12):
                ritmo.metti(piattino(caso, True), t0 + q * sed, 0.05, 0.2)
        # melodia: motivo, motivo, risposta, motivo; sull'ultima battuta tace
        frase = risposta if b % 4 == 2 else motivo
        if b < battute - 1:
            for r, g in frase:
                nota = s["scala"][g]
                if r in (0, 8):    # sui tempi forti una nota dell'accordo
                    nota = min((n + 12 * k for n in acc for k in (0, 1, 2)), key=lambda n: (abs(n - nota), n))
                forza = caso.uniform(0.75, 1.0)
                for eco, vol in ((0, 1.0), (3, 0.32), (6, 0.13)):
                    melodia.metti(pizzico(nota, 0.55, forza), t0 + (r + eco) * sed, 0.235 * s["melodia"] * vol, (-0.35, 0.45, -0.55)[eco // 3])
    # accordo finale che si spegne
    fine = battute * batt
    for i, n in enumerate(s["accordi"][0] + (s["accordi"][0][0] + 24,)):
        armonia.metti(piano(n, 1.6, 0.9), fine + i * 0.03, 0.13, (i - 2) * 0.25)
    ritmo.metti(basso(s["bassi"][0], 1.5, 0.9), fine, 0.165)
    colpo_cassa(fine, 0.4)

    for c in cambi:
        if 0.4 < c < durata - 0.5:
            extra.metti(soffio(caso), c - 0.3, 0.11, caso.uniform(-0.4, 0.4))
    musica = armonia.x * schiaccia + ritmo.x + melodia.x
    # mentre Quadro parla la musica si abbassa un poco
    for quando, commento, umore in battute_quadro:
        v = voce(commento, umore, s["scala"], caso)
        extra.metti(v, quando, 0.1, 0.3)
        a, b = int(max(0, quando - 0.05) * SR), int((quando + len(v) / SR) * SR)
        curva = np.ones(musica.shape[1])
        curva[a:b] = 0.72
        k = int(0.04 * SR)
        musica = musica * np.convolve(curva, np.ones(k) / k, "same")
    if tracce is not None:
        tracce.update(armonia=armonia.x * schiaccia, ritmo=ritmo.x, melodia=melodia.x, extra=extra.x)
    if solo_effetti:    # soffi e voce di Quadro da sovrapporre a un brano della libreria di Instagram
        x = (extra.x + 0.2 * riverbero(extra.x, caso, 0.9))[:, : int(durata * SR)]
        return 0.25 * x / max(1e-6, np.max(np.abs(x)))
    x = musica + extra.x + 0.16 * riverbero(armonia.x + 1.3 * melodia.x + 0.6 * extra.x, caso)
    x = np.vstack([filtra(c, 15000, 32) for c in x])[:, : int(durata * SR)]
    x = np.tanh(1.25 * x / np.quantile(np.abs(x), 0.999) * 0.8)
    n = int(0.5 * SR)
    x[:, -n:] *= np.linspace(1, 0, n) ** 1.5
    x[:, : int(0.005 * SR)] *= np.linspace(0, 1, int(0.005 * SR))
    # volume simile a quello degli altri Reel (circa -15 LUFS), senza mai saturare
    x *= 0.1 / np.sqrt(np.mean(filtra(x.mean(0), 9000, 180) ** 2))
    return x * min(1.0, 0.85 / np.max(np.abs(x)))


def salva(x, file):
    with wave.open(str(file), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((np.clip(x, -1, 1).T * 32767).astype("<i2").tobytes())


def per_reel(post, durata, file, file_effetti=None):
    """Colonna sonora del Reel descritto in out/post.json. In file_effetti va la versione con i soli suoni, senza musica."""
    cartelli = post["reel"]
    tempi = [float(c.get("secondi") or durata / len(cartelli)) for c in cartelli]
    inizi = [sum(tempi[:i]) for i in range(len(tempi))]
    stile = post.get("musica")
    if stile not in STILI:
        stile = list(STILI)[zlib.crc32(post["titolo"].encode()) % len(STILI)]
    parla = [(t + (0.7 if i else 1.0), c.get("commento", ""), c.get("umore", "neutro")) for i, (t, c) in enumerate(zip(inizi, cartelli)) if c.get("commento")]
    salva(componi(stile, durata, inizi[1:], parla, post["titolo"]), file)
    if file_effetti:
        salva(componi(stile, durata, inizi[1:], parla, post["titolo"], solo_effetti=True), file_effetti)
    return stile


if __name__ == "__main__":
    if len(sys.argv) != 4 or sys.argv[1] not in STILI:
        sys.exit(__doc__)
    salva(componi(sys.argv[1], float(sys.argv[2]), (6, 12, 18, 24), ((1, "Io ci metto di più a finirne uno.", "sorpreso"), (6.7, "Io soffro di vertigini.", "scettico"))), sys.argv[3])
