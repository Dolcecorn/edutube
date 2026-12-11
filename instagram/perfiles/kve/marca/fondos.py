"""Genera los fondos abstractos de KVE Design Studio (fondo casi negro #030110 con luces magenta, violeta y
naranja, como el kit de marca).

KVE todavía no tiene banco de fotos propio: estos fondos cumplen ese rol (fotos/ + fotos.json). Cada uno
representa una línea de servicio (web, marketing, automatización e IA, infraestructura TI) con íconos de
líneas finas con resplandor, burbujas tipo "molécula" del logo y un grano fino.
El motivo queda arriba a la derecha: a la izquierda va el logo y abajo el texto de las láminas.
Uso: python3 instagram/perfiles/kve/marca/fondos.py
"""
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

S = 2
W, H = 1080 * S, 1920 * S
NEGRO = np.array([5, 2, 18], float)
MAGENTA = (248, 0, 248)
VIOLETA = (108, 4, 198)
LILA = (170, 110, 255)
NARANJA = (255, 96, 11)
BLANCO = (240, 239, 242)
DIR = Path(__file__).resolve().parent / "fotos"


def base(luces, semilla):
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    img = NEGRO * np.ones((H, W, 1), np.float32)
    for cx, cy, r, color, k in luces:
        d2 = ((x / W - cx) ** 2 + ((y / H - cy) * 0.56) ** 2) / (r * r)
        img += np.exp(-d2)[..., None] * np.array(color, np.float32)[None, None, :] * k * 0.3
    v = np.sqrt((x / W - 0.5) ** 2 + ((y / H - 0.5) * 0.7) ** 2)
    img *= (1 - 0.5 * np.clip((v - 0.25) / 0.5, 0, 1) ** 1.5)[..., None]
    im = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).convert("RGBA")
    r = np.random.default_rng(semilla)
    b = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(b)
    for _ in range(12):
        rad = r.uniform(30, 120) * S
        cx, cy = r.uniform(0, W), r.uniform(0, H * 0.7)
        col = [MAGENTA, LILA, NARANJA][int(r.integers(0, 3))]
        d.ellipse([cx - rad, cy - rad, cx + rad, cy + rad], fill=col + (int(r.uniform(10, 26)),))
    im.alpha_composite(b.filter(ImageFilter.GaussianBlur(16 * S)))
    return im


def capa():
    return Image.new("RGBA", (W, H), (0, 0, 0, 0))


def brillo(img, c, glow=12, fuerza=1.3, desenfoque=0):
    if desenfoque:
        c = c.filter(ImageFilter.GaussianBlur(desenfoque * S))
    halo = c.filter(ImageFilter.GaussianBlur(glow * S))
    halo.putalpha(halo.split()[3].point(lambda v: int(min(255, v * fuerza))))
    img.alpha_composite(halo)
    img.alpha_composite(c)


def esfera(d, cx, cy, rad, c1, c2):
    """Burbuja con degradado (como las del logo)."""
    pasos = 24
    for i in range(pasos):
        t = i / (pasos - 1)
        col = tuple(int(c1[k] + (c2[k] - c1[k]) * t) for k in range(3))
        rr = rad * (1 - 0.55 * t)
        ox, oy = -rad * 0.25 * t, -rad * 0.25 * t
        d.ellipse([cx + ox - rr, cy + oy - rr, cx + ox + rr, cy + oy + rr], fill=col + (255,))


def moleculas(img, semilla, n=6, zona=(0.05, 0.6)):
    """Burbujas unidas por tallos, como el símbolo de KVE, desenfocadas al fondo."""
    r = np.random.default_rng(semilla)
    c = capa()
    d = ImageDraw.Draw(c)
    pts = [(r.uniform(0.05, 0.95) * W, r.uniform(*zona) * H, r.uniform(18, 60) * S) for _ in range(n)]
    for (x0, y0, _), (x1, y1, _) in zip(pts, pts[1:]):
        if math.hypot(x1 - x0, y1 - y0) < 0.35 * W:
            d.line([x0, y0, x1, y1], fill=VIOLETA + (255,), width=int(14 * S))
    for x, y, rad in pts:
        esfera(d, x, y, rad, VIOLETA, MAGENTA if r.random() < 0.6 else LILA)
    img.alpha_composite(c.filter(ImageFilter.GaussianBlur(5 * S)))


def arriba(c, alto=290, x_centro=770, y_ini=250):
    """Reduce el motivo y lo deja arriba a la derecha (y 250-540): a la izquierda va el logo y abajo el texto,
    tanto en reels como en historias."""
    m = c.crop(c.getbbox() or (0, 0, W, H))
    k = min(alto * S / m.height, 400 * S / m.width)
    m = m.resize((int(m.width * k), int(m.height * k)), Image.LANCZOS)
    out = capa()
    out.alpha_composite(m, (x_centro * S - m.width // 2, y_ini * S))
    return out


def grano(img, semilla):
    r = np.random.default_rng(semilla)
    a = np.asarray(img.convert("RGB")).astype(np.int16)
    a = a + r.normal(0, 3.5, a.shape[:2])[..., None].astype(np.int16)
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def caja(d, x0, y0, x1, y1, col, w=4, rad=26):
    d.rounded_rectangle([x0 * S, y0 * S, x1 * S, y1 * S], radius=rad * S, outline=col + (255,), width=w * S)


def linea(d, pts, col, w=4):
    d.line([(x * S, y * S) for x, y in pts], fill=col + (255,), width=w * S, joint="curve")


def punto(d, x, y, rad, col, alfa=255):
    d.ellipse([(x - rad) * S, (y - rad) * S, (x + rad) * S, (y + rad) * S], fill=col + (alfa,))


# ---------- motivos ----------

def red_nodos(d, r):
    pts = [(r.uniform(80, 1000), r.uniform(120, 1050)) for _ in range(34)]
    for i, (x0, y0) in enumerate(pts):
        for x1, y1 in pts[i + 1:]:
            if math.hypot(x1 - x0, y1 - y0) < 230:
                linea(d, [(x0, y0), (x1, y1)], LILA, 2)
    for x, y in pts:
        punto(d, x, y, r.uniform(4, 10), [MAGENTA, NARANJA, BLANCO][int(r.integers(0, 3))])


def navegador(d, r):
    caja(d, 150, 220, 930, 900, LILA, 5)
    linea(d, [(150, 300), (930, 300)], LILA, 4)
    for i, col in enumerate([MAGENTA, NARANJA, LILA]):
        punto(d, 200 + i * 40, 260, 12, col)
    caja(d, 200, 350, 880, 560, MAGENTA, 4, 18)
    linea(d, [(240, 420), (620, 420)], BLANCO, 10)
    linea(d, [(240, 470), (520, 470)], LILA, 6)
    caja(d, 240, 500, 420, 540, NARANJA, 4, 20)
    for i in range(3):
        caja(d, 200 + i * 233, 600, 400 + i * 233, 840, LILA, 3, 16)
        punto(d, 300 + i * 233, 680, 28, [MAGENTA, NARANJA, LILA][i], 200)
        linea(d, [(240 + i * 233, 770), (360 + i * 233, 770)], BLANCO, 4)


def codigo(d, r):
    linea(d, [(250, 330), (130, 560), (250, 790)], MAGENTA, 12)
    linea(d, [(830, 330), (950, 560), (830, 790)], MAGENTA, 12)
    linea(d, [(600, 300), (480, 820)], NARANJA, 10)
    y = 330
    for _ in range(9):
        x = 300 + int(r.integers(0, 3)) * 40
        largo = r.uniform(120, 360)
        col = [LILA, BLANCO, MAGENTA, NARANJA][int(r.integers(0, 4))]
        if not (430 < x + largo / 2 < 650):
            linea(d, [(x, y), (min(800, x + largo), y)], col, 8)
        y += 58


def movil(d, r):
    caja(d, 360, 180, 720, 960, LILA, 6, 56)
    linea(d, [(490, 220), (590, 220)], LILA, 6)
    caja(d, 400, 270, 680, 460, MAGENTA, 4, 20)
    for i in range(4):
        linea(d, [(400, 520 + i * 55), (680 - i * 60, 520 + i * 55)], [BLANCO, LILA][i % 2], 7)
    caja(d, 400, 760, 680, 830, NARANJA, 5, 34)
    punto(d, 540, 910, 18, LILA, 150)


def chat(d, r):
    caja(d, 140, 240, 700, 400, LILA, 5, 40)
    linea(d, [(200, 300), (600, 300)], BLANCO, 8)
    linea(d, [(200, 350), (480, 350)], LILA, 6)
    caja(d, 380, 470, 940, 630, MAGENTA, 5, 40)
    linea(d, [(440, 530), (860, 530)], BLANCO, 8)
    linea(d, [(440, 580), (700, 580)], MAGENTA, 6)
    caja(d, 140, 700, 600, 820, LILA, 5, 40)
    for i in range(3):
        punto(d, 260 + i * 60, 760, 14, NARANJA)
    # robot simple
    caja(d, 760, 720, 940, 880, NARANJA, 5, 30)
    punto(d, 815, 790, 14, BLANCO)
    punto(d, 885, 790, 14, BLANCO)
    linea(d, [(850, 720), (850, 680)], NARANJA, 5)
    punto(d, 850, 670, 12, MAGENTA)


def flujo(d, r):
    cajas = [(140, 260), (440, 260), (740, 260), (440, 560), (140, 820), (740, 820)]
    cols = [MAGENTA, LILA, NARANJA, MAGENTA, LILA, NARANJA]
    for (x, y), col in zip(cajas, cols):
        caja(d, x, y, x + 200, y + 130, col, 5, 22)
        linea(d, [(x + 40, y + 65), (x + 160, y + 65)], BLANCO, 6)
    for a, b in [(0, 1), (1, 2)]:
        linea(d, [(cajas[a][0] + 200, 325), (cajas[b][0], 325)], LILA, 4)
    linea(d, [(540, 390), (540, 560)], LILA, 4)
    linea(d, [(540, 690), (540, 760), (240, 760), (240, 820)], LILA, 4)
    linea(d, [(540, 760), (840, 760), (840, 820)], LILA, 4)
    for x, y in [(540, 560), (240, 820), (840, 820)]:
        punto(d, x, y, 9, BLANCO)


def servidores(d, r):
    for i in range(6):
        y = 230 + i * 125
        caja(d, 260, y, 820, y + 100, LILA, 5, 14)
        for k in range(3):
            punto(d, 320 + k * 40, y + 50, 10, [MAGENTA, NARANJA, LILA][(i + k) % 3])
        for k in range(6):
            linea(d, [(560 + k * 38, y + 28), (560 + k * 38, y + 72)], LILA, 4)


def nube(d, r):
    for cx, cy, rad in [(400, 520, 150), (560, 430, 190), (730, 530, 140)]:
        d.arc([(cx - rad) * S, (cy - rad) * S, (cx + rad) * S, (cy + rad) * S], 150, 390, fill=LILA + (255,),
              width=6 * S)
    linea(d, [(255, 600), (865, 600)], LILA, 6)
    for x, col in [(380, MAGENTA), (540, NARANJA), (700, MAGENTA)]:
        linea(d, [(x, 600), (x, 800)], col, 4)
        caja(d, x - 55, 800, x + 55, 880, col, 4, 12)
        punto(d, x - 25, 840, 7, BLANCO)


def graficos(d, r):
    alturas = [180, 260, 230, 360, 450, 560]
    for i, h in enumerate(alturas):
        x = 200 + i * 120
        col = [LILA, LILA, MAGENTA, MAGENTA, NARANJA, NARANJA][i]
        caja(d, x, 900 - h, x + 80, 900, col, 5, 10)
    linea(d, [(150, 900), (950, 900)], BLANCO, 4)
    pts = [(240, 640), (360, 560), (480, 600), (600, 450), (720, 380), (860, 250)]
    linea(d, pts, BLANCO, 6)
    for x, y in pts:
        punto(d, x, y, 12, NARANJA)
    linea(d, [(820, 245), (870, 245), (870, 295)], BLANCO, 6)


def diana(d, r):
    for i, col in enumerate([LILA, MAGENTA, LILA, NARANJA]):
        rad = 330 - i * 80
        d.ellipse([(540 - rad) * S, (560 - rad) * S, (540 + rad) * S, (560 + rad) * S], outline=col + (255,),
                  width=6 * S)
    punto(d, 540, 560, 30, MAGENTA)
    linea(d, [(860, 240), (560, 540)], NARANJA, 8)
    linea(d, [(860, 240), (900, 200)], NARANJA, 8)
    linea(d, [(860, 240), (880, 280), (920, 240), (860, 240)], NARANJA, 5)


def calendario(d, r):
    caja(d, 200, 230, 880, 900, LILA, 6, 30)
    linea(d, [(200, 360), (880, 360)], LILA, 5)
    for x in (330, 750):
        linea(d, [(x, 190), (x, 270)], MAGENTA, 10)
    for fila in range(4):
        for col in range(5):
            x, y = 260 + col * 125, 410 + fila * 115
            ocupado = r.random() < 0.3
            caja(d, x, y, x + 90, y + 80, MAGENTA if ocupado else LILA, 3 if not ocupado else 5, 12)
    linea(d, [(625, 655), (655, 690), (705, 625)], NARANJA, 9)


def capas(d, r):
    for i, col in enumerate([LILA, MAGENTA, NARANJA]):
        y = 330 + i * 170
        pts = [(540, y), (860, y + 150), (540, y + 300), (220, y + 150), (540, y)]
        linea(d, pts, col, 6)
    for x, y in [(540, 330), (860, 480), (220, 480)]:
        punto(d, x, y, 9, BLANCO)


def escudo(d, r):
    pts = [(540, 210), (840, 320), (820, 620), (540, 900), (260, 620), (240, 320), (540, 210)]
    linea(d, pts, LILA, 8)
    pts2 = [(540, 290), (760, 370), (745, 600), (540, 810), (335, 600), (320, 370), (540, 290)]
    linea(d, pts2, MAGENTA, 4)
    linea(d, [(430, 560), (510, 640), (670, 470)], NARANJA, 14)


def ondas(d, r):
    for k in range(7):
        pts = []
        for i in range(0, 1081, 20):
            pts.append((i, 520 + 60 * k + 110 * math.sin(i / 160 + k * 0.6)))
        linea(d, pts, [MAGENTA, LILA, NARANJA, LILA, MAGENTA, LILA, NARANJA][k], 3)


FONDOS = [
    ("red-nodos.jpg", red_nodos, [(0.2, 0.25, 0.4, MAGENTA, 1), (0.8, 0.6, 0.4, VIOLETA, 1.2)],
     "Red de nodos conectados con luces magenta y naranja (inteligencia artificial, automatización, integraciones, tecnología en general)"),
    ("navegador-web.jpg", navegador, [(0.5, 0.3, 0.5, VIOLETA, 1.2), (0.9, 0.1, 0.3, NARANJA, 0.6)],
     "Ventana de navegador con un sitio web en construcción (desarrollo web, sitios corporativos, landing pages, presencia digital)"),
    ("codigo.jpg", codigo, [(0.3, 0.3, 0.45, MAGENTA, 0.9), (0.8, 0.5, 0.4, VIOLETA, 1.1)],
     "Símbolos de código </> con líneas de programación (desarrollo de software a medida, full stack, sistemas de gestión)"),
    ("movil.jpg", movil, [(0.5, 0.3, 0.45, VIOLETA, 1.2), (0.15, 0.6, 0.3, MAGENTA, 0.7)],
     "Teléfono con una página adaptada a móvil y un botón de acción (sitio responsive, landing page, conversión, WhatsApp)"),
    ("chat-bot.jpg", chat, [(0.3, 0.3, 0.45, VIOLETA, 1.1), (0.85, 0.45, 0.35, NARANJA, 0.6)],
     "Burbujas de conversación y un pequeño robot (chatbots, atención automática por WhatsApp, empleados virtuales con IA)"),
    ("flujo-automatizacion.jpg", flujo, [(0.5, 0.35, 0.5, VIOLETA, 1.2), (0.1, 0.1, 0.3, MAGENTA, 0.6)],
     "Diagrama de flujo con cajas conectadas (automatización de procesos, reservas, cotizaciones, integraciones entre sistemas)"),
    ("servidores.jpg", servidores, [(0.5, 0.3, 0.45, VIOLETA, 1.2), (0.9, 0.55, 0.3, MAGENTA, 0.6)],
     "Rack de servidores con luces de estado (infraestructura TI, administración de servidores Linux, soporte, continuidad)"),
    ("nube.jpg", nube, [(0.5, 0.25, 0.45, VIOLETA, 1.1), (0.2, 0.55, 0.3, NARANJA, 0.5)],
     "Nube conectada a varios equipos (cloud computing, AWS, migraciones, respaldos, hosting)"),
    ("graficos.jpg", graficos, [(0.6, 0.3, 0.45, MAGENTA, 0.8), (0.3, 0.55, 0.4, VIOLETA, 1.1)],
     "Gráfico de barras y línea en alza (marketing digital, Meta Ads, métricas, resultados, captación de clientes)"),
    ("diana.jpg", diana, [(0.5, 0.3, 0.45, VIOLETA, 1.1), (0.85, 0.1, 0.3, NARANJA, 0.7)],
     "Diana con una flecha en el centro (estrategia, público objetivo, campañas publicitarias, objetivos comerciales)"),
    ("calendario-reservas.jpg", calendario, [(0.4, 0.3, 0.45, VIOLETA, 1.1), (0.8, 0.5, 0.3, MAGENTA, 0.6)],
     "Calendario con horas tomadas y un visto (automatización de reservas y agendamiento, planificación, contenido mensual)"),
    ("capas-virtualizacion.jpg", capas, [(0.5, 0.35, 0.45, VIOLETA, 1.2), (0.15, 0.15, 0.3, NARANJA, 0.5)],
     "Capas apiladas en perspectiva (virtualización VMware, arquitectura de sistemas, integración de ERP como Odoo o SAP)"),
    ("escudo.jpg", escudo, [(0.5, 0.3, 0.45, MAGENTA, 0.8), (0.3, 0.6, 0.4, VIOLETA, 1.1)],
     "Escudo con un visto (mantención, respaldos, seguridad, soporte tecnológico, continuidad operativa)"),
    ("ondas.jpg", ondas, [(0.3, 0.3, 0.45, MAGENTA, 0.9), (0.8, 0.45, 0.4, NARANJA, 0.6)],
     "Ondas de luz magenta, violeta y naranja (portada genérica, marca KVE, transformación digital, innovación)"),
]


def main():
    DIR.mkdir(parents=True, exist_ok=True)
    lista = []
    for i, (archivo, motivo, luces, desc) in enumerate(FONDOS):
        img = base(luces, i)
        moleculas(img, 100 + i, zona=(0.05, 0.4))
        c = capa()
        motivo(ImageDraw.Draw(c), np.random.default_rng(200 + i))
        brillo(img, arriba(c))
        out = grano(img.resize((W // S, H // S), Image.LANCZOS), i)
        out.save(DIR / archivo, quality=90)
        lista.append({"archivo": archivo, "descripcion": desc, "orientacion": "vertical"})
        print(archivo)
    (DIR / "fotos.json").write_text(json.dumps(lista, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
