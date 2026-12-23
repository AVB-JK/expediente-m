"""Números en formato español para la interfaz, las gráficas y los archivos exportados."""
from __future__ import annotations

import math


def es(v: float | None, dec: int = 2) -> str:
    """1234.5 → '1.234,50'; el signo menos es el tipográfico (−)."""
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return "—"
    if math.isinf(v):
        return "∞" if v > 0 else "−∞"
    s = f"{v:,.{dec}f}"
    if float(s.replace(",", "")) == 0:
        s = s.lstrip("-")
    return s.replace(",", "§").replace(".", ",").replace("§", ".").replace("-", "−")


def es_signo(v: float, dec: int = 2) -> str:
    """Con signo explícito: '+8,51', '−295,00', '0,00'."""
    s = es(v, dec)
    return s if s.startswith("−") or s.strip("0,.") == "" else "+" + s


def es_k(v: float, signo: bool = False) -> str:
    """Compacto para etiquetas: 124.321 → '124,3 k'; 1.250.000 → '1,25 M'."""
    a = abs(v)
    if a >= 1e6:
        s = es(v / 1e6, 2) + " M"
    elif a >= 1e4:
        s = es(v / 1e3, 1) + " k"
    else:
        s = es(v, 0 if a >= 100 else 2)
    if signo and not s.startswith("−") and v != 0:
        s = "+" + s
    return s


def tex(v: float) -> str:
    """Número para LaTeX con coma decimal: 0.05 → '0{,}05'."""
    s = f"{v:.6g}"
    if "e" in s:
        s = f"{v:.8f}".rstrip("0").rstrip(".")
    return s.replace(".", "{,}")


def co(v: float) -> str:
    """Coeficiente que multiplica a una variable: el 1 no se escribe."""
    return "" if abs(v - 1) < 1e-12 else tex(v)
