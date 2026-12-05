"""Reels e historias con estilo "neon" (marca.json "estilo_video": "neon", ej. KVE Design Studio).

Replica el reel que KVE ya tiene publicado (pedido de Eleva, 2026-12-05):
- Fondo casi negro con una ilustración 3D de Canva abajo a la derecha (fotos con "composicion": "abajo").
- Título en mayúsculas con letra condensada (Bebas Neue, marca/fuentes/titulos/), arriba a la izquierda;
  la última línea va en degradado violeta -> magenta -> naranja.
- Cada línea entra por separado: aparece en gris, desenfocada y un poco corrida a la izquierda, y se
  enciende a su color en ~0,45 s; luego se dibuja una rayita naranja bajo el título.
- El texto de apoyo sale como viñetas (una por frase) con un ícono de flecha, de a una.
- Corte seco entre escenas (la música marca cada corte con un golpe: ver musica_premium.py) y la duración
  de cada escena se ajusta al pulso de la música.
- Cierre: logo y "KVE DESIGN STUDIO" en degradado al centro, sobre negro.
"""
import re
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

import diseno
from video import FPS, H, W, _audio, _ease, _hex

MARGEN = 72
ANCHO_TIT = W - 2 * MARGEN
ANCHO_VIN = 500            # las viñetas quedan a la izquierda: a la derecha va la ilustración
GRIS = (95, 86, 118)
DEGRADADO = [(150, 70, 255), (248, 0, 248), (255, 96, 11)]
NARANJA = (255, 96, 11)
FONDO = (8, 4, 18)
DUR_CIERRE = 2.8


# ---------- piezas ----------

def _f_tit(tam):
    propias = sorted((diseno.MARCA_DIR / "fuentes" / "titulos").glob("*.ttf"))
    return ImageFont.truetype(str(propias[0]), tam) if propias else diseno._fuente(True, tam)


def _degradado(w, h, colores=DEGRADADO):
    x = np.linspace(0, 1, max(2, w))[None, :, None]
    n = len(colores) - 1
    seg = np.minimum((x * n).astype(int), n - 1)
    loc = x * n - seg
    c = np.array(colores, np.float32)
    rgb = c[seg[..., 0]] * (1 - loc) + c[np.minimum(seg[..., 0] + 1, n)] * loc
    return Image.fromarray(np.repeat(rgb, h, 0).astype(np.uint8), "RGB")


def _texto(texto, fuente, color, degradado=False, pad=24):
    """Texto como imagen RGBA (sin recortes); color liso o degradado horizontal."""
    medir = ImageDraw.Draw(Image.new("L", (1, 1)))
    x0, y0, x1, y1 = medir.textbbox((0, 0), texto, font=fuente)
    w, h = x1 - x0 + 2 * pad, y1 - y0 + 2 * pad
    mascara = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mascara).text((pad - x0, pad - y0), texto, font=fuente, fill=255)
    base = _degradado(w, h) if degradado else Image.new("RGB", (w, h), color)
    im = base.convert("RGBA")
    im.putalpha(mascara)
    return im, (-pad, y0 - pad)


def _alfa(im, a):
    if a >= 0.999:
        return im
    im = im.copy()
    im.putalpha(im.split()[3].point(lambda v: int(v * max(0.0, a))))
    return im


def _envolver(texto, fuente, ancho):
    return diseno._envolver(ImageDraw.Draw(Image.new("L", (1, 1))), texto, fuente, ancho)


def _fondo(ruta, escala=0.84):
    """Ilustración de Canva reducida y anclada abajo a la derecha (deja libre arriba a la izquierda para el
    texto), fundida con el fondo oscuro, más un velo suave arriba a la izquierda."""
    im = Image.new("RGBA", (W, H), FONDO + (255,))
    if ruta and Path(ruta).exists():
        ilus = diseno._cubrir(ruta, W, H).resize((int(W * escala), int(H * escala)), Image.LANCZOS).convert("RGBA")
        w, h = ilus.size
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        borde = np.clip(xx / 140, 0, 1) * np.clip(yy / 260, 0, 1)
        ilus.putalpha(Image.fromarray((borde * 255).astype(np.uint8)))
        im.alpha_composite(ilus, (W - w, H - h))
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    velo = np.clip(1 - (x / W) * 0.9 - np.clip((y / H - 0.4) / 0.25, 0, 1), 0, 1) * 0.5
    capa = np.zeros((H, W, 4), np.uint8)
    capa[..., :3] = FONDO
    capa[..., 3] = (velo * 255).astype(np.uint8)
    im.alpha_composite(Image.fromarray(capa, "RGBA"))
    return im


def _icono(color, tam=46):
    """Círculo con contorno y flecha (como las viñetas del reel de referencia)."""
    s = 4
    im = Image.new("RGBA", (tam * s, tam * s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse([3 * s, 3 * s, (tam - 3) * s, (tam - 3) * s], outline=color + (255,), width=3 * s)
    c = tam * s / 2
    d.line([c - 9 * s, c, c + 9 * s, c], fill=(255, 255, 255, 255), width=3 * s)
    d.line([c + 2 * s, c - 7 * s, c + 9 * s, c, c + 2 * s, c + 7 * s], fill=(255, 255, 255, 255), width=3 * s,
           joint="curve")
    return im.resize((tam, tam), Image.LANCZOS)


def _frases(texto, maximo=3):
    partes = [p.strip(" .") for p in re.split(r"(?<=[.;:!?])\s+|\n+", texto.strip()) if p.strip(" .")]
    return partes[:maximo]


class _Linea:
    """Una línea del título con sus versiones (gris desenfocada y final) para la animación de entrada."""

    def __init__(self, texto, fuente, degradado, x, y):
        self.final, off = _texto(texto, fuente, (255, 255, 255), degradado)
        self.gris, _ = _texto(texto, fuente, GRIS)
        self.borrosas = [self.gris.filter(ImageFilter.GaussianBlur(r)) for r in (9, 5, 2)]
        self.pos = (x + off[0], y + off[1])

    def pintar(self, img, p):
        """p de 0 a 1: gris borroso y corrido -> nítido a su color."""
        if p <= 0:
            return
        e = _ease(min(1.0, p))
        dx = int(-28 * (1 - e))
        x, y = self.pos[0] + dx, self.pos[1]
        if e < 1:
            nivel = min(2, int(e * 3))
            img.alpha_composite(_alfa(self.borrosas[nivel], min(1.0, p * 3) * (1 - e)), (x, y))
        img.alpha_composite(_alfa(self.final, e), (x, y))


def _titulo(texto, y0, ancho=ANCHO_TIT, tam_max=150, tam_min=96, max_lineas=4):
    texto = texto.upper().strip()
    for tam in range(tam_max, tam_min - 1, -6):
        f = _f_tit(tam)
        lineas = _envolver(texto, f, ancho)
        if len(lineas) <= max_lineas:
            break
    if len(lineas) == 1 and len(texto.split()) > 1:   # el degradado necesita una línea propia
        palabras = texto.split()
        lineas = [" ".join(palabras[:-1]), palabras[-1]]
    alto = int(tam * 0.98)
    objs = [_Linea(ln, f, i == len(lineas) - 1, MARGEN, y0 + i * alto) for i, ln in enumerate(lineas)]
    return objs, y0 + len(lineas) * alto


class _Vineta:
    """Viñeta: ícono de flecha y texto en mayúsculas condensadas (como el reel de referencia)."""

    def __init__(self, texto, color, x, y, ancho=ANCHO_VIN):
        f = _f_tit(52)
        lineas = _envolver(texto.upper(), f, ancho - 74)
        self.icono = _icono(color)
        self.lineas = [_texto(ln, f, (255, 255, 255), pad=10) for ln in lineas]
        self.x, self.y = x, y
        self.alto = max(56, 52 * len(self.lineas) + 6)

    def pintar(self, img, p):
        if p <= 0:
            return
        e = _ease(min(1.0, p))
        tam = max(1, int(46 * (0.6 + 0.4 * e)))
        ic = _alfa(self.icono.resize((tam, tam), Image.LANCZOS), e)
        img.alpha_composite(ic, (self.x + (46 - tam) // 2, self.y + 2 + (46 - tam) // 2))
        for j, (im, off) in enumerate(self.lineas):
            img.alpha_composite(_alfa(im, e), (self.x + 70 + off[0] + int(-24 * (1 - e)), self.y + j * 52 + off[1]))


class _Contacto:
    """Recuadro con contorno en degradado y los datos de contacto (escena final / historias)."""

    def __init__(self, x, y, titulo=None, ancho=ANCHO_VIN + 120):
        m = diseno.marca()
        f = _f_tit(58)
        f2 = diseno._fuente(False, 32)
        filas = []
        if titulo:
            filas.append(_texto(titulo.upper(), _f_tit(54), None, degradado=True, pad=8))
        if m.get("telefono"):
            filas.append(_texto("WhatsApp " + m["telefono"], f, (255, 255, 255), pad=8))
        if m.get("web"):
            filas.append(_texto(m["web"], f2, (220, 210, 240), pad=8))
        alto = 44 + sum(im.height - 6 for im, _ in filas) + 30
        caja = Image.new("RGBA", (ancho, alto), (0, 0, 0, 0))
        borde = _degradado(ancho, alto).convert("RGBA")
        mascara = Image.new("L", (ancho, alto), 0)
        dm = ImageDraw.Draw(mascara)
        dm.rounded_rectangle([0, 0, ancho - 1, alto - 1], radius=34, fill=255)
        dm.rounded_rectangle([4, 4, ancho - 5, alto - 5], radius=30, fill=0)
        borde.putalpha(mascara)
        relleno = Image.new("RGBA", (ancho, alto), (0, 0, 0, 0))
        ImageDraw.Draw(relleno).rounded_rectangle([4, 4, ancho - 5, alto - 5], radius=30, fill=FONDO + (200,))
        caja.alpha_composite(relleno)
        caja.alpha_composite(borde)
        yy = 26
        for im, off in filas:
            caja.alpha_composite(im, (34 + off[0] + 8, yy))
            yy += im.height - 6
        self.img, self.x, self.y, self.alto = caja, x, y, alto

    def pintar(self, img, p):
        if p <= 0:
            return
        e = _ease(min(1.0, p))
        img.alpha_composite(_alfa(self.img, e), (self.x, self.y + int(40 * (1 - e))))


def _barra(img, x, y, p, largo=96):
    if p > 0:
        ImageDraw.Draw(img).rectangle([x, y, x + int(largo * _ease(min(1.0, p))), y + 7], fill=NARANJA + (255,))


def _logo(alto):
    for nombre in ("logo-blanco.png", "logo.png"):
        ruta = diseno.MARCA_DIR / nombre
        if ruta.exists():
            lg = Image.open(ruta).convert("RGBA")
            return lg.resize((int(lg.width * alto / lg.height), alto), Image.LANCZOS)
    return None


# ---------- escenas ----------

class _Escena:
    def __init__(self, titulo, texto, foto, primera=False, ultima=False, dur=4.0):
        self.fondo = _fondo(diseno.FOTOS_DIR / foto if foto and not foto.endswith(".mp4") else None)
        self.dur = dur
        y = 250
        self.logo = _logo(96) if primera else None
        if self.logo:
            y = 290
        self.lineas, y_fin = _titulo(titulo, y)
        self.y_barra = y_fin + 22
        self.t_barra = 0.15 + 0.2 * len(self.lineas) + 0.3
        y = self.y_barra + 56
        self.items = []
        t = self.t_barra + 0.35
        if ultima:
            self.items.append((t, _Contacto(MARGEN, y, None)))
            frases = _frases(texto, 1) if not diseno.marca().get("telefono") else []
        else:
            frases = _frases(texto)
        for j, fr in enumerate(frases):
            v = _Vineta(fr, NARANJA if j % 2 == 0 else DEGRADADO[1], MARGEN, y)
            self.items.append((t + 0.4 * j, v))
            y += v.alto + 26

    def cuadro(self, tl):
        z = 1.0 + 0.035 * min(1.0, tl / max(self.dur, 0.1))
        if z > 1.001:
            cw, ch = int(W / z), int(H / z)
            img = self.fondo.crop(((W - cw) // 2, (H - ch) // 2, (W + cw) // 2, (H + ch) // 2)).resize((W, H), Image.BILINEAR)
        else:
            img = self.fondo.copy()
        if self.logo:
            img.alpha_composite(_alfa(self.logo, _ease(min(1.0, tl / 0.35))), (MARGEN - 6, 120))
        for i, ln in enumerate(self.lineas):
            ln.pintar(img, (tl - (0.12 + 0.2 * i)) / 0.45)
        _barra(img, MARGEN, self.y_barra, (tl - self.t_barra) / 0.35)
        for t0, item in self.items:
            item.pintar(img, (tl - t0) / 0.4)
        return img


def _cierre(tl):
    img = Image.new("RGBA", (W, H), FONDO + (255,))
    lg = _logo(190)
    if lg:
        e = _ease(min(1.0, tl / 0.6))
        k = 0.9 + 0.1 * e
        im = _alfa(lg.resize((int(lg.width * k), int(lg.height * k)), Image.LANCZOS), e)
        img.alpha_composite(im, ((W - im.width) // 2, int(H * 0.42) - im.height // 2))
    nombre = diseno.marca().get("nombre", "").upper()
    if nombre:
        im, off = _texto(nombre, _f_tit(92), None, degradado=True)
        e = _ease(min(1.0, max(0.0, tl - 0.35) / 0.6))
        img.alpha_composite(_alfa(im, e), ((W - im.width) // 2, int(H * 0.42) + 150 + int(20 * (1 - e))))
    return img


def _pulso(musica):
    """Duración de un tiempo de la música (s), si la pista es del estilo premium."""
    try:
        import musica_premium
        sem = getattr(musica, "semilla", None)
        return 60 / musica_premium.tempo(sem) if sem else None
    except Exception:
        return None


def _pista(musica, total, golpe, cortes):
    if callable(musica):
        try:
            return musica(total, golpe, cortes)
        except TypeError:
            return musica(total, golpe)
    return musica


def _codificar(cuadros, total, destino, entradas, filtros):
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-", *entradas, *filtros, "-t", f"{total:.2f}",
           "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(destino)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    ultimo = None
    for f in range(int(total * FPS)):
        ultimo = cuadros(f / FPS)
        proc.stdin.write(ultimo.convert("RGB").tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("ffmpeg falló al codificar el video")
    return ultimo


def reel(escenas, destino, voz=None, musica=None, locuciones=None):
    """escenas: [(titulo, texto, foto)]. La última es el llamado a la acción (con los datos de contacto)."""
    pulso = _pulso(musica)
    prep = []
    for i, esc in enumerate(escenas):
        titulo, texto = esc[0], esc[1]
        foto = esc[2] if len(esc) > 2 else None
        foto = foto.split("+")[0] if foto else None
        palabras = len(f"{titulo} {texto}".split())
        dur = min(7.0, max(3.4, 1.4 + 0.27 * palabras))
        if locuciones and i < len(locuciones) and locuciones[i]:
            from video import RETRASO_VOZ, _duracion
            dur = max(dur, _duracion(locuciones[i]) + RETRASO_VOZ + 0.5)
        if pulso:   # ajustar al pulso: múltiplos de medio compás (2 tiempos)
            dur = max(2, round(dur / (2 * pulso))) * 2 * pulso
        prep.append(_Escena(titulo, texto, foto, primera=i == 0, ultima=i == len(escenas) - 1, dur=dur))
    inicios, acc = [], 0.0
    for e in prep:
        inicios.append(acc)
        acc += e.dur
    total = acc + DUR_CIERRE
    pista = _pista(musica, total, acc, inicios[1:])
    entradas, filtros, voz = _audio([e.dur for e in prep], locuciones, total, acc, pista, voz)

    def cuadro(t):
        if t >= acc:
            return _cierre(t - acc)
        i = max(j for j, s in enumerate(inicios) if s <= t)
        return prep[i].cuadro(t - inicios[i])

    destino = Path(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)
    _codificar(cuadro, total, destino, entradas, filtros)
    return destino


def historia(etiqueta, gancho, texto, llamado, destino, foto=None, duracion=15.0, musica=None):
    """Historia de 15 s: etiqueta, gancho en grande, viñeta y recuadro de contacto, con la misma animación.
    También deja la imagen final como 01.jpg (respaldo si el video no se puede subir)."""
    fondo = _fondo(diseno.FOTOS_DIR / foto if foto else None)
    logo = _logo(90)
    f_tag = _f_tit(48)
    tag, off_tag = _texto((etiqueta or "").upper(), f_tag, (255, 255, 255), pad=6)
    y = 270
    lineas, y_fin = _titulo(gancho, y + 90, tam_max=150, max_lineas=4)
    y_barra = y_fin + 20
    items = []
    yv = y_barra + 52
    for j, fr in enumerate(_frases(texto, 2)):
        v = _Vineta(fr, NARANJA if j == 0 else DEGRADADO[1], MARGEN, yv)
        items.append((1.6 + 0.4 * j, v))
        yv += v.alto + 22
    items.append((2.6, _Contacto(MARGEN, yv + 20, llamado)))

    def cuadro(t):
        z = 1.0 + 0.04 * t / duracion
        cw, ch = int(W / z), int(H / z)
        img = fondo.crop(((W - cw) // 2, (H - ch) // 2, (W + cw) // 2, (H + ch) // 2)).resize((W, H), Image.BILINEAR)
        if logo:
            img.alpha_composite(_alfa(logo, _ease(min(1.0, t / 0.4))), (MARGEN - 6, 120))
        if etiqueta:
            e = _ease(min(1.0, max(0.0, t - 0.3) / 0.35))
            if e > 0:
                caja = Image.new("RGBA", (tag.width + 30, 64), (0, 0, 0, 0))
                fondo_tag = _degradado(tag.width + 30, 64).convert("RGBA")
                m = Image.new("L", fondo_tag.size, 0)
                ImageDraw.Draw(m).rounded_rectangle([0, 0, fondo_tag.width - 1, 63], radius=32, fill=255)
                fondo_tag.putalpha(m)
                caja.alpha_composite(fondo_tag)
                caja.alpha_composite(tag, (15 + off_tag[0] + 6, 4))
                img.alpha_composite(_alfa(caja, e), (MARGEN, y))
        for i, ln in enumerate(lineas):
            ln.pintar(img, (t - (0.55 + 0.2 * i)) / 0.45)
        _barra(img, MARGEN, y_barra, (t - (0.6 + 0.2 * len(lineas))) / 0.35)
        for t0, item in items:
            item.pintar(img, (t - t0) / 0.4)
        return img

    pista = _pista(musica, duracion, duracion - 2.0, [])
    pista = Path(pista) if pista else diseno.MARCA_DIR / "musica.mp3"
    entradas = ["-stream_loop", "-1", "-i", str(pista)] if pista.exists() else \
        ["-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo"]
    filtros = ["-map", "0:v", "-map", "1:a"] + (["-af", f"afade=t=out:st={duracion - 0.5:.2f}:d=0.5"]
                                               if pista.exists() else [])
    destino = Path(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)
    ultimo = _codificar(cuadro, duracion, destino, entradas, filtros)
    ultimo.convert("RGB").save(destino.parent / "01.jpg", quality=92)
    return destino
