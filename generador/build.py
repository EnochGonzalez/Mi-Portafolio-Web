"""Genera el blog (index.html, about.html y proyectos/<slug>.html) a partir del contenido del CMS.

Uso (desde la carpeta del blog):
    python generador/build.py --api http://localhost:8000     # lee la API, actualiza datos/contenido.json y genera
    python generador/build.py                                  # sin API: genera desde datos/contenido.json
    python generador/build.py --seguimiento https://TU-API.onrender.com   # además, cuenta las visitas en el CMS

Variables de entorno equivalentes: CMS_API_URL (--api), SITE_BASE_URL (--sitio) y CMS_SEGUIMIENTO_URL (--seguimiento).
El seguimiento de visitas es opcional y está APAGADO si no das la dirección: se agrega a cada página una línea que carga
<dirección>/t.js. Debe ser la dirección PÚBLICA de la API (no localhost), porque queda escrita en el HTML que se publica.
Si la API no responde y existe datos/contenido.json, se construye con esa copia (a menos que uses --exigir-api).
Si la API responde pero NO trae ningún proyecto y la copia guardada sí los tenía, se detiene (casi seguro es un error,
por ejemplo una base de datos vacía): así nunca se publica un blog vacío por accidente. Con --permitir-vacio se acepta.
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

import cms_api
import sitio
from urllib.parse import urlsplit

RAIZ = Path(__file__).resolve().parent.parent


def main(argv: list[str] | None = None, raiz: Path = RAIZ, cliente=None) -> int:
    parser = argparse.ArgumentParser(description="Genera el blog a partir del contenido del CMS.")
    parser.add_argument("--api", default=os.getenv("CMS_API_URL"), help="URL de la API (por defecto, la variable CMS_API_URL)")
    parser.add_argument("--sitio", default=os.getenv("SITE_BASE_URL", "https://segope.vercel.app"), help="dirección pública del blog")
    parser.add_argument("--seguimiento", default=os.getenv("CMS_SEGUIMIENTO_URL", ""),
                        help="dirección PÚBLICA de la API del CMS para contar visitas (por defecto, CMS_SEGUIMIENTO_URL; vacía = sin seguimiento)")
    parser.add_argument("--salida", default=None, help="carpeta de salida (por defecto, la raíz del blog)")
    parser.add_argument("--exigir-api", action="store_true", help="falla si la API no responde, en vez de usar la copia local")
    parser.add_argument("--permitir-vacio", action="store_true", help="acepta que la API no traiga ningún proyecto (por defecto es un error)")
    args = parser.parse_args(argv)

    seguimiento = args.seguimiento.strip().rstrip("/")
    if seguimiento:
        partes = urlsplit(seguimiento)
        if partes.scheme not in ("http", "https") or not partes.hostname or partes.path or partes.query or partes.fragment:
            print(f"ERROR: --seguimiento debe ser solo la dirección de la API, con https://, por ejemplo https://mi-api.onrender.com (recibí «{args.seguimiento}»).", file=sys.stderr)
            return 1
        if partes.hostname in ("localhost", "127.0.0.1", "::1"):
            print("AVISO: el seguimiento apunta a tu computadora. Sirve para probar, pero NO lo subas: las páginas publicadas "
                  "intentarían contar las visitas en el localhost de cada visitante.", file=sys.stderr)

    instantanea = raiz / "datos" / "contenido.json"
    cache = raiz / "datos" / "archivos"
    avisos: list[str] = []
    contenido = None

    if args.api:
        try:
            anterior = cms_api.leer_instantanea(instantanea) if instantanea.is_file() else None
        except (ValueError, KeyError):
            anterior = None                                  # la copia anterior estaba dañada: no sirve para comparar
        try:
            contenido = cms_api.descargar_contenido(args.api, cliente=cliente)
            if anterior and anterior.get("proyectos") and not contenido["proyectos"] and not args.permitir_vacio:
                print(f"ERROR: la API no devolvió ningún proyecto publicado, pero la copia guardada tiene {len(anterior['proyectos'])}.\n"
                      "       Casi seguro es un error (¿base de datos vacía o API recién creada?) y no se genera el blog para no publicarlo vacío.\n"
                      "       Si archivaste todos tus proyectos a propósito, ejecuta de nuevo con --permitir-vacio.", file=sys.stderr)
                return 1
            cms_api.guardar_instantanea(contenido, instantanea)
            avisos += cms_api.descargar_archivos(contenido, cache)
            print(f"Contenido leído de {args.api} y guardado en datos/contenido.json")
        except cms_api.ErrorApi as error:
            if args.exigir_api or not instantanea.is_file():
                print(f"ERROR: {error}", file=sys.stderr)
                return 1
            print(f"AVISO: {error}\n       Se usa la copia guardada en datos/contenido.json", file=sys.stderr)
    if contenido is None:
        try:
            contenido = cms_api.leer_instantanea(instantanea)
        except cms_api.ErrorApi as error:
            print(f"ERROR: {error}", file=sys.stderr)
            return 1
        print(f"Contenido leído de datos/contenido.json (generado el {contenido.get('generado_en', '?')})")

    ajustes = sitio.Ajustes(sitio_url=args.sitio, seguimiento_url=seguimiento)
    paginas, avisos_pagina = sitio.renderizar(contenido, ajustes, raiz / "plantillas", cache, raiz)
    salida = Path(args.salida).resolve() if args.salida else raiz
    sitio.escribir(paginas, salida, raiz, cache)

    for aviso in avisos + avisos_pagina:
        print(f"AVISO: {aviso}", file=sys.stderr)
    proyectos = len(contenido["proyectos"])
    if seguimiento:
        print(f"Seguimiento de visitas: activado ({seguimiento}/t.js, sitio «{ajustes.dominio}»)")
    if sitio.ARCHIVO_TEMA in paginas:
        print(f"Apariencia personalizada: {sitio.ARCHIVO_TEMA}")
    print(f"Listo: {sum(1 for ruta in paginas if ruta.endswith('.html'))} páginas ({proyectos} proyectos) en {salida}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
