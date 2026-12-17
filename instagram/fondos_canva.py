#!/usr/bin/env python3
"""Baja al banco de fotos los fondos diseñados en Canva (sin texto) que pidió la tarea programada.

La tarea (Claude con la conexión de Canva) crea el fondo, lo exporta en PNG y deja el enlace firmado en
marca/fotos/pedidos.json: [{"archivo": "chatbot-3.jpg", "url": "https://export-download.canva.com/...",
"descripcion": "...", "orientacion": "vertical"}]. Los enlaces vencen en unas horas, así que este script
corre en GitHub Actions apenas se sube el pedido (instagram-fondos.yml): descarga cada imagen, la deja en
1080x1920 JPG, la suma (o reemplaza) en fotos.json y borra pedidos.json. El texto lo animan después
video.py / video_premium.py encima del fondo, como con cualquier foto.
Uso: PERFIL=kve python3 instagram/fondos_canva.py
"""
import io
import json
import urllib.request

from PIL import Image, ImageOps

import perfil

FOTOS = perfil.BASE / "marca" / "fotos"
PEDIDOS = FOTOS / "pedidos.json"
TAM = (1080, 1920)


def main():
    if not PEDIDOS.exists():
        print("Sin pedidos.")
        return
    pedidos = json.loads(PEDIDOS.read_text(encoding="utf-8"))
    indice = FOTOS / "fotos.json"
    banco = json.loads(indice.read_text(encoding="utf-8")) if indice.exists() else []
    errores = 0
    for p in pedidos:
        archivo = p["archivo"].rsplit(".", 1)[0] + ".jpg"
        try:
            with urllib.request.urlopen(urllib.request.Request(p["url"], headers={"User-Agent": "edutube"}), timeout=60) as r:
                im = Image.open(io.BytesIO(r.read())).convert("RGB")
        except Exception as e:  # enlace vencido o caído: se informa y sigue con el resto
            print(f"ERROR {archivo}: {e}")
            errores += 1
            continue
        ImageOps.fit(im, TAM, Image.LANCZOS).save(FOTOS / archivo, quality=90)
        banco = [f for f in banco if f["archivo"] != archivo]
        banco.append({"archivo": archivo, "descripcion": p["descripcion"],
                      "orientacion": p.get("orientacion", "vertical"),
                      **({"origen": "canva"}), **({k: p[k] for k in ("evitar", "solo_eventos", "composicion") if k in p})})
        print(f"OK {archivo}")
    indice.write_text(json.dumps(banco, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    PEDIDOS.unlink()
    if errores:
        raise SystemExit(f"{errores} fondo(s) no se pudieron bajar")


if __name__ == "__main__":
    main()
