"""Modelo de un mercado competitivo con empresas y grupos de consumidores definidos uno a uno.

Sin interfaz: lo usan la app (app.py) y las pruebas. Unidades libres: precio en € por unidad, cantidades en
unidades del bien.

Empresas: coste total C(q) = CF + CV(q). La forma de CV la elige el usuario; de ella salen CMg, CVMe, CMe y la curva
de oferta (CMg por encima del umbral de producción). A corto plazo el coste fijo es irrecuperable (la empresa produce
si p ≥ mín CVMe); a largo plazo es evitable (produce sólo si p ≥ mín CMe).

Mercado: el consumidor paga p_c y el productor recibe p_s, con p_c = (1 + τ − σ)·p_s + t − s (impuesto y subvención
ad valorem τ, σ sobre el precio del productor; por unidad t, s). Además: precio máximo, precio mínimo (con o sin
compra pública del excedente) y cuota de producción.
"""
from __future__ import annotations

import math
import random
from functools import lru_cache
from dataclasses import dataclass, field, replace

import numpy as np
from scipy.integrate import quad
from scipy.optimize import brentq

# =============================================================================
# Formas de coste
# =============================================================================
# Para cada forma: nombre, fórmulas (LaTeX) y parámetros (etiqueta, valor por defecto, mínimo, paso, rango aleatorio)
FORMAS_COSTE = {
    "cuadratica": {
        "nombre": "Cuadrática (CMg lineal)",
        "CV": r"CV(q) = a\,q + b\,q^{2}", "CMg": r"CMg(q) = a + 2b\,q",
        "params": {"a": ("a", 10.0, 0.0, 1.0, (5, 30)), "b": ("b", 1.0, 0.01, 0.1, (0.5, 2.0))},
    },
    "cubica": {
        "nombre": "Cúbica (costes en U)",
        "CV": r"CV(q) = a\,q - b\,q^{2} + c\,q^{3}", "CMg": r"CMg(q) = a - 2b\,q + 3c\,q^{2}",
        "params": {"a": ("a", 30.0, 0.0, 1.0, None), "b": ("b", 2.0, 0.0, 0.1, (1.0, 3.0)),
                   "c": ("c", 0.05, 0.001, 0.005, (0.02, 0.08))},
    },
    "potencial": {
        "nombre": "Potencial",
        "CV": r"CV(q) = a\,q^{b}", "CMg": r"CMg(q) = a\,b\,q^{b-1}",
        "params": {"a": ("a", 0.5, 0.001, 0.05, (0.2, 1.5)), "b": ("b (> 1)", 2.5, 1.05, 0.1, (1.8, 3.0))},
    },
    "exponencial": {
        "nombre": "Exponencial",
        "CV": r"CV(q) = \frac{a}{b}\left(e^{b\,q} - 1\right)", "CMg": r"CMg(q) = a\,e^{b\,q}",
        "params": {"a": ("a", 10.0, 0.01, 1.0, (5, 25)), "b": ("b", 0.06, 0.001, 0.005, (0.03, 0.08))},
    },
    "constante": {
        "nombre": "CMg constante (con capacidad)",
        "CV": r"CV(q) = a\,q,\quad q \le \bar{q}", "CMg": r"CMg(q) = a",
        "params": {"a": ("a", 40.0, 0.0, 1.0, (20, 60))},
    },
}

FORMAS_DEMANDA = {
    "lineal": {"nombre": "Lineal", "q": r"q(p) = a - b\,p",
               "params": {"a": ("a", 30.0, 0.01, 1.0, (15, 50)), "b": ("b", 0.25, 0.001, 0.01, (0.1, 0.5))}},
    "exponencial": {"nombre": "Exponencial", "q": r"q(p) = a\,e^{-b\,p}",
                    "params": {"a": ("a", 40.0, 0.01, 1.0, (20, 60)), "b": ("b", 0.03, 0.001, 0.005, (0.01, 0.05))}},
    "isoelastica": {"nombre": "Elasticidad constante", "q": r"q(p) = a\,p^{-b}\quad (p < c)",
                    "params": {"a": ("a", 500.0, 0.01, 10.0, (200, 1500)), "b": ("b (elasticidad)", 1.2, 0.05, 0.05, (0.6, 2.0)),
                               "c": ("c (precio de reserva)", 150.0, 0.01, 5.0, (100, 250))}},
}

CAPACIDAD_POR_DEFECTO = 50.0


# =============================================================================
# Empresas
# =============================================================================
@dataclass(frozen=True)
class Empresa:
    nombre: str = "Empresa"
    forma: str = "cubica"
    a: float = 30.0
    b: float = 2.0
    c: float = 0.05
    CF: float = 200.0
    capacidad: float = 0.0  # 0 = sin límite
    n: int = 1  # número de empresas idénticas a esta

    # ---------------------------------------------------------------- validez
    def problemas(self) -> list[str]:
        p = []
        if self.forma not in FORMAS_COSTE:
            return [f"forma de coste desconocida: {self.forma}"]
        if self.CF < 0:
            p.append("el coste fijo no puede ser negativo")
        if self.n < 1:
            p.append("debe haber al menos una empresa")
        if self.forma == "cuadratica" and self.b <= 0:
            p.append("b debe ser positivo para que el CMg crezca")
        if self.forma == "cubica":
            if self.c <= 0:
                p.append("c debe ser positivo")
            elif self.a <= self.b ** 2 / (3 * self.c):
                p.append(f"con estos valores el CMg sería negativo: hace falta a > b²/(3c) = {self.b ** 2 / (3 * self.c):.4g}")
        if self.forma == "potencial" and (self.b <= 1 or self.a <= 0):
            p.append("hace falta a > 0 y b > 1 para que el CMg crezca")
        if self.forma == "exponencial" and (self.a <= 0 or self.b <= 0):
            p.append("a y b deben ser positivos")
        if self.forma == "constante" and self.capacidad <= 0:
            p.append(f"con CMg constante hace falta una capacidad máxima (se usa {CAPACIDAD_POR_DEFECTO:g})")
        return p

    def valida(self) -> bool:
        return not [m for m in self.problemas() if "se usa" not in m]

    @property
    def cap(self) -> float:
        if self.capacidad > 0:
            return self.capacidad
        return CAPACIDAD_POR_DEFECTO if self.forma == "constante" else math.inf

    # ---------------------------------------------------------------- costes
    def CV(self, q):
        q = np.asarray(q, dtype=float)
        a, b, c = self.a, self.b, self.c
        if self.forma == "cuadratica":
            v = a * q + b * q ** 2
        elif self.forma == "cubica":
            v = a * q - b * q ** 2 + c * q ** 3
        elif self.forma == "potencial":
            v = a * np.power(np.maximum(q, 0.0), b)
        elif self.forma == "exponencial":
            v = a / b * np.expm1(b * q)
        else:
            v = a * q
        return v

    def CMg(self, q):
        q = np.asarray(q, dtype=float)
        a, b, c = self.a, self.b, self.c
        if self.forma == "cuadratica":
            return a + 2 * b * q
        if self.forma == "cubica":
            return a - 2 * b * q + 3 * c * q ** 2
        if self.forma == "potencial":
            return a * b * np.power(np.maximum(q, 0.0), b - 1)
        if self.forma == "exponencial":
            return a * np.exp(b * q)
        return np.full_like(q, a)

    def C(self, q):
        return self.CF + self.CV(q)

    def CVMe(self, q):
        q = np.asarray(q, dtype=float)
        with np.errstate(divide="ignore", invalid="ignore"):
            v = self.CV(q) / q
        return np.where(q > 0, v, self.CMg(0.0))

    def CFMe(self, q):
        q = np.asarray(q, dtype=float)
        with np.errstate(divide="ignore"):
            return np.where(q > 0, self.CF / np.where(q > 0, q, 1.0), np.inf)

    def CMe(self, q):
        return self.CVMe(q) + self.CFMe(q)

    def q_cmg(self, p):
        """Cantidad con CMg(q) = p en la rama creciente del CMg (sin capacidad ni umbral)."""
        p = np.asarray(p, dtype=float)
        a, b, c = self.a, self.b, self.c
        with np.errstate(invalid="ignore", divide="ignore"):
            if self.forma == "cuadratica":
                q = (p - a) / (2 * b)
            elif self.forma == "cubica":
                q = (b + np.sqrt(np.maximum(b * b - 3 * c * (a - p), 0.0))) / (3 * c)
            elif self.forma == "potencial":
                q = np.power(np.maximum(p, 0.0) / (a * b), 1.0 / (b - 1))
            elif self.forma == "exponencial":
                q = np.log(np.maximum(p, 1e-300) / a) / b
            else:
                q = np.where(p >= a, np.inf, 0.0)
        return np.maximum(q, 0.0)

    # ---------------------------------------------------------------- umbrales
    @lru_cache(maxsize=None)
    def minimo_CVMe(self) -> tuple[float, float]:
        """(q, valor) del mínimo del CVMe en (0, capacidad]: el precio de cierre."""
        if self.forma == "cubica":
            q = min(self.b / (2 * self.c), self.cap)
            return q, float(self.CVMe(q))
        return 0.0, float(self.CMg(0.0))

    @lru_cache(maxsize=None)
    def minimo_CMe(self) -> tuple[float, float]:
        """(q, valor) del mínimo del CMe en (0, capacidad]: el umbral de rentabilidad."""
        if self.CF <= 0:
            return self.minimo_CVMe()
        if self.forma == "constante":
            return self.cap, float(self.CMe(self.cap))
        q0, _ = self.minimo_CVMe()
        g = lambda q: q * float(self.CMg(q)) - float(self.CV(q)) - self.CF  # noqa: E731  (= q²·dCMe/dq)
        lo, hi = max(q0, 1e-12), max(q0, 1.0) * 2
        while g(hi) < 0 and hi < 1e12:
            hi *= 2
        q = brentq(g, lo, hi, xtol=1e-12, rtol=1e-13) if g(lo) < 0 else lo
        if q > self.cap:
            q = self.cap
        return q, float(self.CMe(q))

    def umbral(self, plazo: str) -> tuple[float, float]:
        return self.minimo_CVMe() if plazo == "corto" else self.minimo_CMe()

    # ---------------------------------------------------------------- oferta
    def oferta(self, p, plazo: str = "corto"):
        """Cantidad que ofrece UNA de estas empresas a precio p."""
        p = np.asarray(p, dtype=float)
        _, pu = self.umbral(plazo)
        q = np.minimum(self.q_cmg(p), self.cap)
        return np.where(p >= pu, q, 0.0)

    def oferta_total(self, p, plazo: str = "corto"):
        return self.n * self.oferta(p, plazo)


def aleatorizar(emp: Empresa, rng: random.Random | None = None, forma: bool = False) -> Empresa:
    """Valores al azar (dentro de rangos razonables) para una empresa; conserva el nombre y el número de copias."""
    rng = rng or random.Random()
    f = rng.choice(list(FORMAS_COSTE)) if forma else emp.forma
    vals = {}
    for k, (_, defecto, _, _, rango) in FORMAS_COSTE[f]["params"].items():
        vals[k] = round(rng.uniform(*rango), 4) if rango else defecto
    if f == "cubica":  # a debe superar b²/(3c) para que el CMg no sea negativo
        piso = vals["b"] ** 2 / (3 * vals["c"])
        vals["a"] = round(piso * rng.uniform(1.15, 1.6) + rng.uniform(0, 10), 2)
    vals.setdefault("b", emp.b)
    vals.setdefault("c", emp.c)
    cap = round(rng.uniform(25, 70), 1) if f == "constante" or rng.random() < 0.3 else 0.0
    return replace(emp, forma=f, a=vals["a"], b=vals["b"], c=vals["c"], CF=round(rng.uniform(0, 400), 2), capacidad=cap)


def copiar(origen: Empresa, destino: Empresa) -> Empresa:
    """Todas las características de `origen` en `destino`, salvo el nombre."""
    return replace(origen, nombre=destino.nombre)


# =============================================================================
# Consumidores
# =============================================================================
@dataclass(frozen=True)
class Grupo:
    nombre: str = "Consumidores"
    forma: str = "lineal"
    a: float = 30.0
    b: float = 0.25
    c: float = 150.0
    n: float = 100.0  # número de consumidores iguales

    def problemas(self) -> list[str]:
        p = []
        if self.forma not in FORMAS_DEMANDA:
            return [f"forma de demanda desconocida: {self.forma}"]
        if self.n < 0:
            p.append("el número de consumidores no puede ser negativo")
        if self.a <= 0 or self.b <= 0:
            p.append("a y b deben ser positivos")
        if self.forma == "isoelastica" and self.c <= 0:
            p.append("el precio de reserva c debe ser positivo")
        return p

    @property
    def precio_reserva(self) -> float:
        if self.forma == "lineal":
            return self.a / self.b
        if self.forma == "isoelastica":
            return self.c
        return math.inf

    def q(self, p):
        """Demanda de UN consumidor."""
        p = np.maximum(np.asarray(p, dtype=float), 0.0)
        if self.forma == "lineal":
            return np.maximum(self.a - self.b * p, 0.0)
        if self.forma == "exponencial":
            return self.a * np.exp(-self.b * p)
        with np.errstate(divide="ignore"):
            v = self.a * np.power(np.maximum(p, 1e-12), -self.b)
        return np.where(p < self.c, v, 0.0)

    def Q(self, p):
        return self.n * self.q(p)


# =============================================================================
# Mercado
# =============================================================================
@dataclass(frozen=True)
class Intervencion:
    impuesto_unidad: float = 0.0  # t (€ por unidad)
    impuesto_ad_valorem: float = 0.0  # τ (fracción del precio del productor)
    subvencion_unidad: float = 0.0  # s
    subvencion_ad_valorem: float = 0.0  # σ
    precio_maximo: float | None = None  # sobre el precio que paga el consumidor
    precio_minimo: float | None = None
    compra_publica: bool = False  # con precio mínimo, el Estado compra el excedente
    cuota: float | None = None  # máximo de unidades que se pueden vender

    @property
    def k(self) -> float:
        return 1.0 + self.impuesto_ad_valorem - self.subvencion_ad_valorem

    @property
    def d(self) -> float:
        return self.impuesto_unidad - self.subvencion_unidad

    def p_consumidor(self, p_s):
        return self.k * np.asarray(p_s, dtype=float) + self.d

    def p_productor(self, p_c):
        return (np.asarray(p_c, dtype=float) - self.d) / self.k

    def ninguna(self) -> bool:
        return self == Intervencion()


@dataclass
class ResultadoEmpresa:
    empresa: Empresa
    q: float  # producción de cada una de las n empresas
    ingreso: float
    CV: float
    CF_pagado: float
    beneficio: float
    activa: bool

    @property
    def CMg(self) -> float:
        return float(self.empresa.CMg(self.q)) if self.activa else math.nan

    @property
    def CMe(self) -> float:
        return float(self.empresa.CMe(self.q)) if self.q > 0 else math.nan


@dataclass
class Resultado:
    p_c: float  # precio que paga el consumidor
    p_s: float  # precio que recibe el productor
    X: float  # cantidad que compran los consumidores
    X_prod: float  # cantidad producida (incluye la compra pública)
    regimen: str
    EC: float = 0.0
    EP: float = 0.0
    beneficios: float = 0.0
    recaudacion: float = 0.0  # impuestos − subvenciones sobre lo vendido
    gasto_compras: float = 0.0  # coste neto de la compra pública
    ET: float = 0.0
    escasez: float = 0.0  # demanda no atendida (precio máximo)
    excedente_oferta: float = 0.0  # oferta no vendida a consumidores (precio mínimo)
    precio_oferta: float = 0.0  # CMg de la industria en X_prod
    empresas: list[ResultadoEmpresa] = field(default_factory=list)
    referencia: "Resultado | None" = None
    avisos: list[str] = field(default_factory=list)

    @property
    def saldo_estado(self) -> float:
        return self.recaudacion - self.gasto_compras

    @property
    def perdida(self) -> float:
        return (self.referencia.ET - self.ET) if self.referencia else 0.0

    @property
    def activas(self) -> int:
        return sum(r.empresa.n for r in self.empresas if r.activa)


class Mercado:
    def __init__(self, empresas, grupos, plazo: str = "corto"):
        self.empresas = [e for e in empresas if e.valida()]
        self.grupos = [g for g in grupos if not g.problemas() and g.n > 0]
        self.plazo = plazo
        self._umbrales = [e.umbral(plazo)[1] for e in self.empresas]
        finitos = [g.precio_reserva for g in self.grupos if math.isfinite(g.precio_reserva)]
        self.p_tope = max(finitos) if finitos else 0.0
        for g in self.grupos:  # demanda exponencial: precio a partir del cual la demanda es despreciable
            if not math.isfinite(g.precio_reserva):
                self.p_tope = max(self.p_tope, math.log(max(g.a, 1e-12) / 1e-9) / g.b)
        if self.p_tope <= 0:
            self.p_tope = 1.0

    # ---------------------------------------------------------------- agregados
    def D(self, p):
        p = np.asarray(p, dtype=float)
        return sum((g.Q(p) for g in self.grupos), np.zeros_like(p))

    def S(self, p):
        p = np.asarray(p, dtype=float)
        return sum((e.oferta_total(p, self.plazo) for e in self.empresas), np.zeros_like(p))

    def P(self, X: float) -> float:
        """Inversa de la demanda: el mayor precio al que se demanda al menos X."""
        if X <= 0:
            return self.p_tope
        if float(self.D(0.0)) < X:
            return 0.0
        lo, hi = 0.0, self.p_tope
        for _ in range(200):
            mid = 0.5 * (lo + hi)
            if float(self.D(mid)) >= X:
                lo = mid
            else:
                hi = mid
        return lo

    def precio_oferta(self, X: float) -> float:
        """Menor precio al que la industria ofrece al menos X (su CMg en X)."""
        if X <= 0:
            return min(self._umbrales, default=0.0)
        hi = max(self.p_tope, 1.0)
        while float(self.S(hi)) < X and hi < 1e12:
            hi *= 2
        if float(self.S(hi)) < X:
            return math.inf
        lo = 0.0
        for _ in range(200):
            mid = 0.5 * (lo + hi)
            if float(self.S(mid)) >= X:
                hi = mid
            else:
                lo = mid
        return hi

    def reparto(self, X: float) -> tuple[list[float], float]:
        """Producción de cada empresa (por unidad de las n) al producir X con el mínimo coste. Devuelve (qs, CMg)."""
        if X <= 0 or not self.empresas:
            return [0.0] * len(self.empresas), self.precio_oferta(0.0)
        q_hi = self.precio_oferta(X)
        if not math.isfinite(q_hi):
            return [float(e.oferta(1e12, self.plazo)) for e in self.empresas], math.inf
        q_lo = q_hi * (1 - 1e-12) - 1e-12
        base = [float(e.oferta(q_lo, self.plazo)) for e in self.empresas]
        alto = [float(e.oferta(q_hi, self.plazo)) for e in self.empresas]
        resto = X - sum(e.n * b for e, b in zip(self.empresas, base))
        marginal = sum(e.n * (h - b) for e, b, h in zip(self.empresas, base, alto))
        f = min(max(resto / marginal, 0.0), 1.0) if marginal > 0 else 0.0
        return [b + f * (h - b) for b, h in zip(base, alto)], q_hi

    def integral_P(self, X: float) -> float:
        """∫_0^X P(z) dz = P(X)·X + ∫_{P(X)}^{∞} D(p) dp (valor que dan los consumidores a X unidades)."""
        if X <= 0:
            return 0.0
        pX = self.P(X)
        cortes = sorted({g.precio_reserva for g in self.grupos if math.isfinite(g.precio_reserva) and g.precio_reserva > pX})
        tramos = [pX] + cortes
        total = 0.0
        for a, b in zip(tramos[:-1], tramos[1:]):
            total += quad(lambda p: float(self.D(p)), a, b, limit=200)[0]
        cola_desde = tramos[-1]
        if any(not math.isfinite(g.precio_reserva) for g in self.grupos):
            total += quad(lambda p: float(self.D(p)), cola_desde, np.inf, limit=200)[0]
        return pX * X + total

    # ---------------------------------------------------------------- equilibrio
    def _equilibrio_libre(self, iv: Intervencion) -> tuple[float, float]:
        """Precio del productor y cantidad con la cuña de impuestos y subvenciones (sin límites)."""
        k, d = iv.k, iv.d
        exceso = lambda ps: float(self.D(max(k * ps + d, 0.0))) - float(self.S(ps))  # noqa: E731
        lo = max(0.0, -d / k) if k > 0 else 0.0
        if exceso(lo) <= 0:
            return lo, min(float(self.D(max(k * lo + d, 0.0))), float(self.S(lo)))
        hi = max(lo * 2, self.p_tope, 1.0)
        while exceso(hi) > 0 and hi < 1e12:
            hi *= 2
        for _ in range(200):
            mid = 0.5 * (lo + hi)
            if exceso(mid) > 0:
                lo = mid
            else:
                hi = mid
        X = min(float(self.D(max(k * lo + d, 0.0))), float(self.S(hi)))
        return hi, X

    def resolver(self, iv: Intervencion = Intervencion(), _referencia: bool = True) -> Resultado:
        avisos = []
        if iv.k <= 0:
            raise ValueError("la subvención ad valorem no puede superar al 100 % más el impuesto ad valorem")
        if iv.precio_maximo is not None and iv.precio_minimo is not None and iv.precio_minimo > iv.precio_maximo:
            raise ValueError("el precio mínimo no puede superar al máximo")
        p_s, X = self._equilibrio_libre(iv)
        p_c = float(iv.p_consumidor(p_s))
        X_prod, escasez, excedente, regimen = X, 0.0, 0.0, "Equilibrio competitivo"
        if not iv.ninguna():
            regimen = "Equilibrio con impuestos o subvenciones" if (iv.k != 1 or iv.d != 0) else regimen

        if iv.cuota is not None and X > iv.cuota:
            X = X_prod = max(iv.cuota, 0.0)
            p_c = self.P(X)
            p_s = float(iv.p_productor(p_c))
            regimen = "Cuota de producción (activa)"
        if iv.precio_maximo is not None and p_c > iv.precio_maximo:
            p_c = iv.precio_maximo
            p_s = float(iv.p_productor(p_c))
            demanda = float(self.D(p_c))
            X = X_prod = min(float(self.S(max(p_s, 0.0))), demanda, iv.cuota if iv.cuota is not None else math.inf)
            escasez = demanda - X
            regimen = "Precio máximo (activo): hay escasez" if escasez > 1e-9 else "Precio máximo (activo)"
            avisos.append("Con escasez se supone racionamiento eficiente: compran los consumidores que más valoran el bien.")
            if p_s < 0:
                avisos.append("El precio máximo deja al productor un precio negativo: nadie produce.")
        elif iv.precio_minimo is not None and p_c < iv.precio_minimo:
            p_c = iv.precio_minimo
            p_s = float(iv.p_productor(p_c))
            X = float(self.D(p_c))
            oferta = float(self.S(p_s))
            if iv.cuota is not None:
                X, oferta = min(X, iv.cuota), min(oferta, iv.cuota)
            if iv.compra_publica:
                X_prod = max(oferta, X)
                excedente = X_prod - X
                regimen = "Precio mínimo (activo) con compra pública del excedente"
                avisos.append("Lo que compra el Estado no se consume: se valora en 0.")
            else:
                X_prod = X
                excedente = max(oferta - X, 0.0)
                regimen = "Precio mínimo (activo): hay excedente de oferta"
                avisos.append("Sin compra pública, se supone que producen las empresas de menor coste.")

        qs, cmg = self.reparto(X_prod)
        res_emp = []
        for e, q in zip(self.empresas, qs):
            activa = q > 1e-12
            ingreso = p_s * q
            cv = float(e.CV(q)) if activa else 0.0
            cf = e.CF if (self.plazo == "corto" or activa) else 0.0
            res_emp.append(ResultadoEmpresa(e, q, ingreso, cv, cf, ingreso - cv - cf, activa))
        beneficios = sum(r.empresa.n * r.beneficio for r in res_emp)
        EP = sum(r.empresa.n * (r.ingreso - r.CV) for r in res_emp)
        if self.plazo == "largo":
            EP = beneficios  # a largo plazo el coste fijo es evitable
        EC = self.integral_P(X) - p_c * X
        recaudacion = (p_c - p_s) * X
        gasto = p_s * (X_prod - X) if (iv.compra_publica and X_prod > X) else 0.0
        ET = EC + EP + recaudacion - gasto
        r = Resultado(p_c, p_s, X, X_prod, regimen, EC, EP, beneficios, recaudacion, gasto, ET, escasez, excedente,
                      cmg, res_emp, None, avisos)
        if _referencia:
            r.referencia = r if iv.ninguna() else self.resolver(Intervencion(), _referencia=False)
        if not self.empresas:
            r.avisos.append("No hay ninguna empresa válida: no hay oferta.")
        if not self.grupos:
            r.avisos.append("No hay ningún grupo de consumidores válido: no hay demanda.")
        return r


# =============================================================================
# Casos por defecto
# =============================================================================
EMPRESAS_EJEMPLO = (
    Empresa("Empresa A", "cubica", 30.0, 2.0, 0.05, 200.0, 0.0, 20),
    Empresa("Empresa B", "cuadratica", 10.0, 1.0, 0.0, 100.0, 0.0, 20),
    Empresa("Empresa C", "exponencial", 10.0, 0.06, 0.0, 150.0, 0.0, 20),
    Empresa("Empresa D", "potencial", 0.5, 2.5, 0.0, 50.0, 0.0, 20),
)

GRUPOS_EJEMPLO = (
    Grupo("Grupo 1", "lineal", 30.0, 0.25, 0.0, 100.0),
    Grupo("Grupo 2", "exponencial", 40.0, 0.03, 0.0, 50.0),
)
