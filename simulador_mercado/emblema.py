"""Emblema de la portada: una ficha con una «M» (coordenadas SVG, y hacia abajo).

La mecha dorada traza primero la «M» y después la ficha. La «M» es el contorno de STIX General Bold (licencia SIL Open
Font).
"""
from functools import lru_cache
from urllib.parse import quote

ANCHO, ALTO = 138.0, 138.0
DESPLAZA = 0.0  # la «M» ya está en su sitio: no se desplaza
ESCUDO = (6.0, 6.0, 126.0, 126.0)  # x, y, ancho y alto de la ficha

REF = "Ref. MK/M"  # referencia impresa en la portada

DIGITOS = ("M95.3 88.6L76.1 88.6L76.1 87.2Q79.2 86.9 80.2 85.9Q81.2 84.9 81.2 82.3L81.2 53.5L66.6 88.6L65.0 88.6L50.4 54.1L50.4 81.1Q50.4 84.5 51.6 85.7Q52.7 86.9 56.3 87.2L56.3 88.6L42.7 88.6L42.7 87.2Q46.1 86.8 47.0 86.0Q48.0 85.1 48.0 82.3L48.0 55.1Q48.0 52.8 47.0 51.9Q46.0 51.1 42.8 50.8L42.8 49.4L57.5 49.4L69.0 76.8L80.7 49.4L95.3 49.4L95.3 50.8Q92.1 51.1 91.1 52.2Q90.2 53.2 90.2 56.5L90.2 81.3Q90.2 84.6 91.1 85.7Q91.9 86.9 95.3 87.2L95.3 88.6Z",)

CONTORNO_ESCUDO = (
    "M69.0 8.0A61.0 61.0 0 0 1 69.0 130.0A61.0 61.0 0 0 1 69.0 8.0Z",
    "M69.0 28.0A41.0 41.0 0 0 1 69.0 110.0A41.0 41.0 0 0 1 69.0 28.0Z",
)

FICHA = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="6.0 6.0 126 126" width="126" height="126"><defs><linearGradient id="o" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#F2DC96"/><stop offset=".58" stop-color="#C9A54C"/><stop offset="1" stop-color="#94712C"/></linearGradient></defs><circle cx="69.0" cy="69.0" r="61.0" fill="#14130F" stroke="url(#o)" stroke-width="3"/><circle cx="69.0" cy="69.0" r="51.0" fill="none" stroke="url(#o)" stroke-width="10" stroke-dasharray="10.014 10.014"/><circle cx="69.0" cy="69.0" r="41.0" fill="#0E0D0B" stroke="url(#o)" stroke-width="2"/></svg>"""


@lru_cache(maxsize=1)
def imagen_escudo() -> str:
    """La ficha como data URI."""
    return "data:image/svg+xml," + quote(FICHA)
