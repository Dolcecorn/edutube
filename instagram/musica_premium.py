"""Estilo de música "premium" (marca.json "estilo_musica": "premium", ej. KVE Design Studio desde 2026-12-05).

Pedido de Eleva: más premium, como el reel que KVE ya tiene publicado. Medido sobre ese reel: ~100 BPM, bombo
tipo 808 cuyo grave baja de tono, mucho brillo (hi-hats y agudos presentes), cortes de la base justo antes de
cada cambio de escena con un golpe al entrar la escena nueva, y volumen alto (-14 LUFS).
Respecto de los otros estilos:
- 96-104 BPM, tono menor, groove de hip hop / trap suave (bombo sincopado, palmas en 2 y 4, hi-hats en
  corcheas con redobles de semicorcheas y tresillos).
- 808: seno con caída de tono y cola larga que toca la raíz del acorde; bombo y bajo en mono (suenan igual en
  el parlante del celular).
- Pad ancho (sierras desafinadas repartidas a izquierda y derecha), campanas FM con una melodía corta y un
  eco estéreo, brillo hasta 16 kHz.
- Escenas: la batería y el bajo se cortan medio tiempo antes de cada corte de escena, con una subida de ruido,
  y la escena nueva entra con un golpe (bombo grave, platillo y acorde).
- Mezcla en estéreo real (sin retardo de toda la mezcla, que cancelaba graves en mono), compresión suave y
  normalización a -14 LUFS.
Cada publicación usa su variante (tonalidad, tempo, progresión, melodía y ritmo) según su semilla.
"""
import hashlib

import numpy as np

SR = 44100

# progresiones en tono menor (grados respecto de la tónica): (raíz, notas del acorde en semitonos)
PROGRESIONES = [
    [(0, [0, 3, 7, 10, 14]), (-4, [0, 4, 7, 11, 14]), (-9, [0, 3, 7, 10, 14]), (-2, [0, 4, 7, 9, 14])],   # i - VI - iv - VII
    [(0, [0, 3, 7, 10, 14]), (-2, [0, 4, 7, 9, 14]), (-4, [0, 4, 7, 11, 14]), (-5, [0, 3, 7, 10])],      # i - VII - VI - v
    [(-4, [0, 4, 7, 11, 14]), (-2, [0, 4, 7, 9, 14]), (0, [0, 3, 7, 10, 14]), (0, [0, 3, 7, 10, 14])],   # VI - VII - i - i
    [(0, [0, 3, 7, 10, 14]), (-7, [0, 3, 7, 10, 14]), (-4, [0, 4, 7, 11, 14]), (-2, [0, 4, 7, 9, 14])],  # i - iv - VI - VII
]
# bombo en semicorcheas de un compás
BOMBOS = [
    [0, 7, 10],
    [0, 3, 10, 14],
    [0, 6, 10, 11],
]
# melodía de campanas: (semicorchea, grado de la escala menor, duración en semicorcheas)
MELODIAS = [
    [(0, 4, 3), (3, 2, 3), (6, 0, 2), (8, 2, 4), (14, 4, 2)],
    [(0, 7, 2), (2, 6, 2), (4, 4, 4), (10, 2, 2), (12, 4, 4)],
    [(2, 4, 2), (4, 6, 2), (6, 7, 6), (14, 6, 2)],
]
ESCALA = [0, 2, 3, 5, 7, 8, 10, 12, 14, 15, 17]


def variante(semilla):
    r = np.random.default_rng(int(hashlib.sha256(str(semilla).encode()).hexdigest()[:8], 16))
    return dict(bpm=int(r.choice([96, 98, 100, 102, 104])), tonica=int(r.choice([50, 52, 53, 55, 57])),
                prog=int(r.integers(0, len(PROGRESIONES))), bombo=int(r.integers(0, len(BOMBOS))),
                mel=int(r.integers(0, len(MELODIAS))), semilla=int(r.integers(0, 2 ** 31)))


def tempo(semilla):
    """BPM de la variante (el video ajusta la duración de las escenas a este pulso)."""
    return variante(semilla)["bpm"]


def hz(n):
    return 440.0 * 2 ** ((n - 69) / 12)


def _fft_filtro(x, bajo=None, alto=None):
    """Filtro suave por FFT: bajo = paso bajo (Hz), alto = paso alto (Hz)."""
    X = np.fft.rfft(x, axis=0)
    f = np.fft.rfftfreq(x.shape[0], 1 / SR)
    g = np.ones_like(f)
    if bajo:
        g *= 1 / np.sqrt(1 + (f / bajo) ** 4)
    if alto:
        g *= 1 / np.sqrt(1 + (alto / np.maximum(f, 1)) ** 4)
    return np.fft.irfft(X * (g[:, None] if x.ndim == 2 else g), n=x.shape[0], axis=0)


def _poner(pista, sonido, t, vol=1.0):
    i = int(round(t * SR))
    if i >= len(pista) or i + len(sonido) <= 0:
        return
    s = sonido
    if i < 0:
        s, i = s[-i:], 0
    f = min(len(pista), i + len(s))
    pista[i:f] += s[: f - i] * vol


# ---------- instrumentos ----------

def ochocientos(freq, dur, glide=0.0):
    """808: seno con golpe inicial (caída de tono rápida) y cola larga; glide baja el tono al final."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = freq * (1 + 2.2 * np.exp(-t / 0.018)) * (1 - glide * np.clip((t - dur * 0.6) / (dur * 0.4), 0, 1))
    fase = 2 * np.pi * np.cumsum(f) / SR
    x = np.sin(fase) + 0.18 * np.sin(2 * fase)
    env = np.minimum(1, t / 0.002) * np.exp(-t / max(0.25, dur * 0.7)) * np.clip((dur - t) / 0.03, 0, 1)
    return np.tanh(1.6 * x * env) / np.tanh(1.6)


def bombo():
    n = int(0.42 * SR)
    t = np.arange(n) / SR
    f = 48 + 160 * np.exp(-t / 0.035)
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.16)
    click = np.random.default_rng(3).uniform(-1, 1, n) * np.exp(-t / 0.002) * 0.35
    return np.tanh(2.0 * (x + click)) / np.tanh(2.0)


def palma(rng):
    """Palma: tres ráfagas de ruido muy juntas y una cola, más un cuerpo tonal."""
    n = int(0.35 * SR)
    t = np.arange(n) / SR
    ruido = rng.uniform(-1, 1, n)
    env = sum(np.exp(-np.maximum(0, t - d) / 0.006) * (t >= d) for d in (0, 0.011, 0.022)) * 0.5
    env += np.exp(-np.maximum(0, t - 0.03) / 0.09) * (t >= 0.03) * 0.6
    cuerpo = np.sin(2 * np.pi * 210 * t) * np.exp(-t / 0.04) * 0.35
    x = _fft_filtro(ruido * env, bajo=9000, alto=900) + cuerpo
    return x / (np.max(np.abs(x)) + 1e-9)


def hat(rng, dur=0.05, abierto=False):
    n = int((0.22 if abierto else dur) * SR)
    t = np.arange(n) / SR
    # metálico: suma de cuadradas inarmónicas + ruido, filtrado arriba
    x = sum(np.sign(np.sin(2 * np.pi * f * t)) for f in (3140, 4170, 5280, 6670, 8110, 9930)) / 6
    x = 0.55 * x + 0.45 * rng.uniform(-1, 1, n)
    x = _fft_filtro(x, bajo=16000, alto=7000)
    x *= np.exp(-t / (0.07 if abierto else 0.016))
    return x / (np.max(np.abs(x)) + 1e-9)


def pad_estereo(freqs, dur, rng):
    """Acorde de sierras desafinadas repartidas en el estéreo, con ataque y salida suaves."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    out = np.zeros((n, 2))
    for k, f in enumerate(freqs):
        for j, d in enumerate((-0.11, -0.04, 0.04, 0.11)):     # desafinación en semitonos
            ff = f * 2 ** (d / 12)
            fase0 = rng.uniform(0, 2 * np.pi)
            x = np.zeros(n)
            for h in range(1, 9):
                if ff * h > 12000:
                    break
                x += np.sin(2 * np.pi * ff * h * t + fase0 * h) / h
            pan = 0.5 + (0.42 if j % 2 else -0.42) * (1 if k % 2 else -1) * 0.8
            out[:, 0] += x * np.sqrt(1 - pan)
            out[:, 1] += x * np.sqrt(pan)
    env = np.minimum(1, t / 0.25) * np.clip((dur - t) / 0.35, 0, 1)
    return out * env[:, None] / (len(freqs) * 4)


def campana(freq, dur):
    """Campana FM brillante (tipo e-piano/bell)."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    mod = np.sin(2 * np.pi * freq * 3.5 * t) * 2.2 * np.exp(-t / 0.25)
    x = np.sin(2 * np.pi * freq * t + mod) + 0.25 * np.sin(2 * np.pi * freq * 2 * t)
    return x * np.minimum(1, t / 0.003) * np.exp(-t / 0.55) * np.clip((dur - t) / 0.05, 0, 1)


def subida(dur, rng):
    """Ruido que sube en brillo y volumen (anuncia el corte de escena)."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    x = rng.uniform(-1, 1, (n, 2))
    # paso alto que se abre: se aproxima con mezcla de dos filtrados
    claro = _fft_filtro(x, alto=3000, bajo=14000)
    oscuro = _fft_filtro(x, bajo=1500, alto=200)
    k = (t / max(t[-1], 1e-6))[:, None]
    return (oscuro * (1 - k) + claro * k) * (k ** 2.2)


def golpe_impacto(rng, dur=2.2):
    """Impacto al entrar una escena: bombo grave largo + platillo filtrado en estéreo."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    boom = np.sin(2 * np.pi * np.cumsum(38 + 90 * np.exp(-t / 0.06)) / SR) * np.exp(-t / 0.7)
    plat = _fft_filtro(rng.uniform(-1, 1, (n, 2)), alto=4500, bajo=15000) * np.exp(-t / 0.6)[:, None]
    return boom, plat


# ---------- composición ----------

def componer(segundos=30.0, semilla=None, golpe=None, cortes=None):
    """Pista premium. golpe: segundo del cierre (logo). cortes: segundos de cada cambio de escena.
    El compás 1 empieza en t=0 (el video ajusta las escenas al pulso con tempo())."""
    v = variante(semilla if semilla is not None else "base")
    rng = np.random.default_rng(v["semilla"])
    beat = 60 / v["bpm"]
    semi = beat / 4
    bar = 4 * beat
    n = int(segundos * SR)
    golpe = min(golpe if golpe is not None else segundos - 3.0, segundos - 0.5)
    cortes = sorted(c for c in (cortes or []) if 0.5 < c < golpe - 0.2)

    mono_bajo = np.zeros(n)           # bombo + 808 (mono)
    bat = np.zeros((n, 2))            # palmas y hats
    pads = np.zeros((n, 2))
    mel = np.zeros(n)
    fx = np.zeros((n, 2))

    k = bombo()
    cl = palma(rng)
    hats = [hat(rng) for _ in range(4)]
    hat_ab = hat(rng, abierto=True)

    def silencio(t):   # la batería y el bajo callan medio tiempo antes de cada corte y antes del golpe final
        return any(c - beat * 0.5 <= t < c for c in cortes) or (golpe - beat <= t < golpe)

    compases = int(np.ceil(golpe / bar))
    prog = PROGRESIONES[v["prog"]]
    for c in range(compases):
        t0 = c * bar
        raiz, notas = prog[c % 4]
        base = v["tonica"] + raiz
        intro = c == 0
        # pad (dos compases de cada acorde si la progresión repite)
        dur_pad = min(bar, golpe - t0)
        if dur_pad > 0.2:
            pads[int(t0 * SR): int(t0 * SR) + int(dur_pad * SR)] += pad_estereo(
                [hz(base + x) for x in notas], dur_pad, rng)[: max(0, n - int(t0 * SR))]
        # melodía de campanas cada dos compases (no en la entrada)
        if not intro and c % 2 == 1:
            for pos, grado, d in MELODIAS[v["mel"]]:
                tt = t0 - bar + pos * semi + bar  # dentro del compás actual
                if tt < golpe - beat:
                    _poner(mel, campana(hz(v["tonica"] + 12 + ESCALA[grado]), d * semi * 2), tt, 0.8)
        # batería
        for s in range(16):
            tt = t0 + s * semi
            if tt >= golpe or silencio(tt):
                continue
            if not intro and s in BOMBOS[v["bombo"]]:
                _poner(mono_bajo, k, tt, 1.0)
                largo = 2 * semi if s != 0 else 4 * semi
                _poner(mono_bajo, ochocientos(hz(base - 24 + 12 * (base - 24 < 33)), largo, 0.0), tt, 0.6)
            if not intro and s in (4, 12):
                _poner(bat, np.stack([cl, cl * 0.92], 1), tt, 0.7)
            # hats: corcheas; en el último tiempo de cada 2 compases, redoble de semicorcheas o tresillos
            if s % 2 == 0 and not (c % 2 == 1 and s >= 12) and not (intro and s < 8):
                h = hats[s // 2 % 4]
                pan = 0.38 if s % 4 else 0.55
                _poner(bat, np.stack([h * (1 - pan), h * pan], 1) * 1.6, tt, 0.42 if s % 4 else 0.55)
            if c % 2 == 1 and s >= 12 and not intro:
                pasos = 3 if c % 4 == 3 else 2
                for j in range(pasos):
                    h = hats[j % 4]
                    _poner(bat, np.stack([h * 0.6, h * 0.4], 1) * 1.6, tt + j * semi / pasos, 0.32 + 0.08 * j)
            if not intro and s == 14 and c % 2 == 0:
                _poner(bat, np.stack([hat_ab * 0.45, hat_ab * 0.55], 1), tt, 0.35)

    # arranque con golpe (el gancho de los 2 primeros segundos no empieza en silencio)
    boom, plat = golpe_impacto(rng, 1.6)
    _poner(mono_bajo, boom, 0.0, 0.8)
    _poner(fx, plat, 0.0, 0.2)
    # cortes de escena: subida antes y golpe con acorde al entrar
    for cte in cortes:
        sub = subida(min(2 * beat, cte), rng)
        _poner(fx, sub, cte - len(sub) / SR, 0.22)
        boom, plat = golpe_impacto(rng, 1.6)
        _poner(mono_bajo, boom, cte, 0.75)
        _poner(fx, plat, cte, 0.18)

    # golpe final: impacto, acorde de tónica largo y campana
    resto = segundos - golpe
    sub = subida(min(2 * bar, golpe), rng)
    _poner(fx, sub, golpe - len(sub) / SR, 0.3)
    boom, plat = golpe_impacto(rng, resto + 0.3)
    _poner(mono_bajo, boom, golpe, 1.0)
    _poner(mono_bajo, ochocientos(hz(v["tonica"] - 24), resto + 0.3, 0.12), golpe, 0.8)
    _poner(fx, plat, golpe, 0.25)
    _poner(pads, pad_estereo([hz(v["tonica"] + x) for x in (0, 3, 7, 10, 14, 19)], resto + 0.3, rng), golpe, 1.4)
    _poner(mel, campana(hz(v["tonica"] + 24), resto + 0.3), golpe + 0.02, 0.9)

    # efectos: eco estéreo de la melodía (3/16 izquierda, 1/4 derecha) y reverb difusa del pad y palmas
    mel_st = np.stack([mel, mel], 1)
    for d, g, lado in ((3 * semi, 0.35, 0), (4 * semi, 0.3, 1), (6 * semi, 0.2, 0), (8 * semi, 0.15, 1)):
        i = int(d * SR)
        mel_st[i:, lado] += mel[:-i] * g
    rev = np.zeros((n, 2))
    fuente = pads * 0.5 + bat * 0.18 + mel_st * 0.3
    for j, (d, g) in enumerate(((0.031, .3), (0.047, .28), (0.067, .25), (0.089, .22), (0.131, .18),
                                (0.197, .13), (0.271, .09), (0.383, .06))):
        i = int(d * SR)
        rev[i:, j % 2] += fuente[:-i, j % 2] * g
        rev[i:, 1 - j % 2] += fuente[:-i, 1 - j % 2] * g * 0.6
    rev = _fft_filtro(rev, bajo=9000, alto=300)

    pads = _fft_filtro(pads, bajo=9000, alto=140)
    mono_bajo = _fft_filtro(mono_bajo, bajo=6000)
    t = np.arange(n) / SR
    # sidechain suave del pad con el bombo
    fase = (t % beat) / beat
    pads *= (0.78 + 0.22 * np.minimum(1, fase / 0.4))[:, None]

    mezcla = (0.85 * np.stack([mono_bajo, mono_bajo], 1) + 0.95 * bat + 0.75 * pads + 0.5 * mel_st
              + 0.7 * fx + 0.45 * rev)
    mezcla *= (np.clip(t / 0.05, 0, 1) * np.clip((segundos - t) / 0.4, 0, 1))[:, None]
    # compresión suave de bus + saturación ligera
    env = np.sqrt(np.maximum(_fft_filtro(np.abs(mezcla).max(1) ** 2, bajo=8), 0))
    env = np.maximum(env, 1e-6)
    umbral = np.percentile(env, 60)
    ganancia = np.where(env > umbral, (umbral / env) ** 0.35, 1.0)
    mezcla *= ganancia[:, None]
    mezcla = np.tanh(1.3 * mezcla / (np.max(np.abs(mezcla)) + 1e-9)) / np.tanh(1.3)
    return mezcla
