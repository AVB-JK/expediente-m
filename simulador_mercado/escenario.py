"""Escenarios del simulador: empresas, consumidores y medidas en orden; guardar y abrir en JSON.

Sin interfaz (lo usan app.py y las pruebas). Un escenario es un diccionario:
    {"empresas": [dict], "grupos": [dict], "medidas": [dict], "plazo": "corto" | "largo"}
Cada empresa, grupo o medida lleva un "id" entero único, que la interfaz usa para las claves de sus controles.

Las medidas se aplican en orden y se acumulan: el paso k es el mercado con las k primeras medidas activas.
"""
from __future__ import annotations

import copy
import json
import math
from itertools import count

from .formato import es
from .modelo import (EMPRESAS_EJEMPLO, FORMAS_COSTE, FORMAS_DEMANDA, GRUPOS_EJEMPLO, Empresa, Grupo,
                     Intervencion)

CAMPOS_EMP = ("nombre", "n", "forma", "a", "b", "c", "CF", "capacidad")
CAMPOS_GRP = ("nombre", "n", "forma", "a", "b", "c")
CAMPOS_MED = ("activa", "unidad", "porcentaje", "valor", "compra")

TIPOS_MEDIDA = {
    "impuesto": {"nombre": "Impuesto", "icono": ":material/receipt_long:",
                 "ayuda": "Por unidad (€) o ad valorem (% sobre el precio que recibe el productor)."},
    "subvencion": {"nombre": "Subvención", "icono": ":material/volunteer_activism:",
                   "ayuda": "Por unidad (€) o ad valorem (% sobre el precio que recibe el productor)."},
    "precio_maximo": {"nombre": "Precio máximo", "icono": ":material/vertical_align_top:",
                      "ayuda": "Lo más que puede pagar el consumidor."},
    "precio_minimo": {"nombre": "Precio mínimo", "icono": ":material/vertical_align_bottom:",
                      "ayuda": "Lo menos que puede pagar el consumidor; el Estado puede comprar lo que sobra."},
    "cuota": {"nombre": "Cuota de producción", "icono": ":material/block:",
              "ayuda": "Máximo de unidades que se pueden vender."},
}

# Empresa de ejemplo cara: a precios normales no produce y se ve en gris en la escalera de costes.
EMPRESA_CARA = Empresa("Empresa E", "constante", 70.0, 0.0, 0.0, 80.0, 40.0, 1)


# =============================================================================
# Conversión entre diccionarios (editables) y objetos del modelo
# =============================================================================
def empresa(d: dict) -> Empresa:
    return Empresa(str(d["nombre"]), d["forma"], float(d["a"]), float(d["b"]), float(d["c"]), float(d["CF"]),
                   float(d["capacidad"]), int(d["n"]))


def grupo(d: dict) -> Grupo:
    return Grupo(str(d["nombre"]), d["forma"], float(d["a"]), float(d["b"]), float(d["c"]), float(d["n"]))


def a_dict(obj: Empresa | Grupo, id_: int) -> dict:
    campos = CAMPOS_EMP if isinstance(obj, Empresa) else CAMPOS_GRP
    return {"id": id_, **{k: getattr(obj, k) for k in campos}}


def tuplas(esc: dict) -> tuple[tuple, tuple]:
    """Empresas y grupos como tuplas (sirven de clave de caché)."""
    emp = tuple((d["nombre"], d["forma"], float(d["a"]), float(d["b"]), float(d["c"]), float(d["CF"]),
                 float(d["capacidad"]), int(d["n"])) for d in esc["empresas"])
    grp = tuple((d["nombre"], d["forma"], float(d["a"]), float(d["b"]), float(d["c"]), float(d["n"]))
                for d in esc["grupos"])
    return emp, grp


# =============================================================================
# Escenarios
# =============================================================================
def escenario_inicial(ids: count) -> dict:
    return {"empresas": [a_dict(e, next(ids)) for e in (*EMPRESAS_EJEMPLO, EMPRESA_CARA)],
            "grupos": [a_dict(g, next(ids)) for g in GRUPOS_EJEMPLO],
            "medidas": [], "plazo": "corto"}


def copiar_escenario(esc: dict, ids: count) -> dict:
    """Copia independiente, con ids nuevos (los controles de la copia no chocan con los del original)."""
    nuevo = copy.deepcopy({k: esc[k] for k in ("empresas", "grupos", "medidas", "plazo")})
    for lista in (nuevo["empresas"], nuevo["grupos"], nuevo["medidas"]):
        for d in lista:
            d["id"] = next(ids)
    return nuevo


# =============================================================================
# Medidas
# =============================================================================
def nueva_medida(tipo: str, id_: int, p: float, X: float) -> dict:
    """Medida con valores de partida razonables para un mercado con precio p y cantidad X."""
    m = {"id": id_, "tipo": tipo, "activa": True, "unidad": 0.0, "porcentaje": 0.0, "valor": 0.0, "compra": False}
    p = p if p > 0 and math.isfinite(p) else 10.0
    if tipo == "impuesto":
        m["unidad"] = round(0.15 * p, 1)
    elif tipo == "subvencion":
        m["unidad"] = round(0.10 * p, 1)
    elif tipo == "precio_maximo":
        m["valor"] = round(0.85 * p, 2)
    elif tipo == "precio_minimo":
        m["valor"] = round(1.15 * p, 2)
    elif tipo == "cuota":
        m["valor"] = round(0.8 * X, 1)
    else:
        raise ValueError(f"tipo de medida desconocido: {tipo}")
    return m


def intervencion(medidas: list[dict]) -> Intervencion:
    """Todas las medidas activas juntas: los impuestos y subvenciones se suman; de los precios y cuotas, el más
    restrictivo."""
    t = tau = s = sigma = 0.0
    pmax = pmin = cuota = None
    compra = False
    for m in medidas:
        if not m.get("activa", True):
            continue
        tipo = m["tipo"]
        if tipo == "impuesto":
            t += float(m["unidad"])
            tau += float(m["porcentaje"]) / 100
        elif tipo == "subvencion":
            s += float(m["unidad"])
            sigma += float(m["porcentaje"]) / 100
        elif tipo == "precio_maximo":
            pmax = float(m["valor"]) if pmax is None else min(pmax, float(m["valor"]))
        elif tipo == "precio_minimo":
            pmin = float(m["valor"]) if pmin is None else max(pmin, float(m["valor"]))
            compra = compra or bool(m["compra"])
        elif tipo == "cuota":
            cuota = float(m["valor"]) if cuota is None else min(cuota, float(m["valor"]))
    return Intervencion(t, tau, s, sigma, pmax, pmin, compra and pmin is not None, cuota)


def descripcion(m: dict) -> str:
    """Resumen corto de una medida: '10 €/u + 5 %', '65,28 €', '1.200 u'."""
    tipo = m["tipo"]
    if tipo in ("impuesto", "subvencion"):
        partes = []
        if float(m["unidad"]):
            partes.append(f"{es(float(m['unidad']))} €/u")
        if float(m["porcentaje"]):
            partes.append(f"{es(float(m['porcentaje']), 1)} %")
        return " + ".join(partes) or "0 €"
    if tipo == "cuota":
        return f"{es(float(m['valor']), 1)} u"
    texto = f"{es(float(m['valor']))} €"
    if tipo == "precio_minimo" and m["compra"]:
        texto += " · compra pública"
    return texto


# =============================================================================
# Guardar y abrir
# =============================================================================
FORMATO = "expediente-m"


def a_json(escenarios: dict[str, dict]) -> str:
    limpio = {k: {c: esc[c] for c in ("empresas", "grupos", "medidas", "plazo")} for k, esc in escenarios.items()}
    return json.dumps({"formato": FORMATO, "version": 1, "escenarios": limpio}, ensure_ascii=False, indent=2)


def _numero(v, nombre: str) -> float:
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        raise ValueError(f"{nombre} debe ser un número")
    return float(v)


def _leer_escenario(datos: dict, ids: count) -> dict:
    if not isinstance(datos, dict):
        raise ValueError("cada escenario debe ser un objeto")
    empresas, grupos, medidas = [], [], []
    for d in datos.get("empresas", []):
        if d.get("forma") not in FORMAS_COSTE:
            raise ValueError(f"forma de costes desconocida: {d.get('forma')!r}")
        e = {"id": next(ids), "nombre": str(d.get("nombre", "Empresa"))[:60], "forma": d["forma"]}
        for c in ("a", "b", "c", "CF", "capacidad"):
            e[c] = _numero(d.get(c, 0.0), f"{c} de {e['nombre']}")
        e["n"] = max(1, int(_numero(d.get("n", 1), f"n de {e['nombre']}")))
        empresas.append(e)
    for d in datos.get("grupos", []):
        if d.get("forma") not in FORMAS_DEMANDA:
            raise ValueError(f"forma de demanda desconocida: {d.get('forma')!r}")
        g = {"id": next(ids), "nombre": str(d.get("nombre", "Grupo"))[:60], "forma": d["forma"]}
        for c in ("a", "b", "c", "n"):
            g[c] = _numero(d.get(c, 0.0), f"{c} de {g['nombre']}")
        grupos.append(g)
    for d in datos.get("medidas", []):
        if d.get("tipo") not in TIPOS_MEDIDA:
            raise ValueError(f"tipo de medida desconocido: {d.get('tipo')!r}")
        medidas.append({"id": next(ids), "tipo": d["tipo"], "activa": bool(d.get("activa", True)),
                        "unidad": _numero(d.get("unidad", 0.0), "unidad"),
                        "porcentaje": _numero(d.get("porcentaje", 0.0), "porcentaje"),
                        "valor": _numero(d.get("valor", 0.0), "valor"), "compra": bool(d.get("compra", False))})
    if not empresas or not grupos:
        raise ValueError("cada escenario necesita al menos una empresa y un grupo de consumidores")
    plazo = datos.get("plazo", "corto")
    return {"empresas": empresas, "grupos": grupos, "medidas": medidas,
            "plazo": plazo if plazo in ("corto", "largo") else "corto"}


def de_json(texto: str | bytes, ids: count) -> dict[str, dict]:
    """Escenarios de un archivo guardado con a_json. Lanza ValueError si el archivo no es válido."""
    try:
        datos = json.loads(texto)
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise ValueError("el archivo no es un JSON válido") from exc
    if not isinstance(datos, dict) or datos.get("formato") != FORMATO:
        raise ValueError("el archivo no es un escenario de este simulador")
    escenarios = datos.get("escenarios")
    if not isinstance(escenarios, dict) or not set(escenarios) <= {"A", "B"} or not escenarios:
        raise ValueError("el archivo debe traer los escenarios A y/o B")
    return {k: _leer_escenario(v, ids) for k, v in escenarios.items()}
