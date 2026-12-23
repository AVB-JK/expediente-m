"""Gráficas interactivas (Plotly) del simulador, con el aspecto «Expediente M» del tema activo (oscuro o claro).

Criterios comunes:
- la serie que importa (la agregada, la demanda y la oferta del mercado) va en tinta fuerte y gruesa; las de cada
  empresa o grupo sólo se dibujan si se pide el desglose, finas y atenuadas;
- rótulos directos en lugar de leyendas: el nombre de cada curva junto a su final y el de cada área dentro de ella;
- los puntos notables (equilibrio, precio de cierre, umbral de rentabilidad, producción) se marcan igual: un punto y
  líneas guía punteadas hasta los ejes; la cifra junto al eje sólo donde no está ya en otra figura de la fila (el
  resto, al pasar el ratón);
- latón para el equilibrio, gris para ejes y guías, lacre sólo para regulación, pérdidas y cierres; rellenos suaves.
"""
from __future__ import annotations

import math

import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from .estilo import OSCURO, color, tema
from .formato import es
from .modelo import Empresa, Grupo, Mercado, Resultado

AREA = OSCURO.AREA  # rellenos del tema oscuro (las pruebas comparan con ellos; cada gráfica usa los del tema activo)
TRAZOS = ("solid", "dash", "dot", "dashdot")
ATENUADA = 0.75  # opacidad de las curvas de cada empresa o grupo (desglose) frente a la agregada
FUENTE = "IBM Plex Sans, Segoe UI, sans-serif"
# Barra de herramientas de cada gráfica: descargar como PNG (con su fondo), zoom y volver.
CONFIG = {"displaylogo": False, "modeBarButtonsToRemove": ["select2d", "lasso2d", "autoScale2d", "toggleSpikelines"],
          "toImageButtonOptions": {"format": "png", "scale": 2}}


# Rapidez: el diseño entero va en el constructor de la figura (aplicarlo después con update_layout costaba ~90 ms por
# gráfica) y sin validar cada propiedad (~160 ms más en la de costes). Las pruebas activan la validación
# (VALIDAR = True) para que un nombre de propiedad mal escrito siga fallando.
VALIDAR = False


def _eje(titulo: str | None = None, rango=None, rejilla: bool = False, **extra) -> dict:
    t = tema()
    d = dict(automargin=True, showgrid=rejilla, gridcolor=t.REJILLA, showline=True, linecolor=t.EJE, tickcolor=t.EJE,
             ticks="outside", ticklen=4, zeroline=False, tickformat=",~r", tickfont=dict(size=11, color=t.GRIS_FRIO),
             title=dict(text=titulo or "", font=dict(size=11.5, color=t.GRIS_FRIO)))
    if rango is not None:
        d["range"] = [float(rango[0]), float(rango[1])]
    d.update(extra)
    return d


def _diseno(alto: int, leyenda: bool = False) -> dict:
    t = tema()
    return dict(
        template={}, paper_bgcolor=t.FONDO, plot_bgcolor=t.FONDO, separators=",.", height=alto,
        hovermode="closest", showlegend=leyenda, font=dict(family=FUENTE, size=12, color=t.MARFIL),
        margin=dict(l=6, r=10, t=10, b=6),
        legend=dict(orientation="h", yanchor="top", y=-0.18, xanchor="left", x=0, font=dict(size=11.5, color=t.GRIS),
                    bgcolor="rgba(0,0,0,0)"),
        hoverlabel=dict(bgcolor=t.PANEL, bordercolor=t.BORDE2, font=dict(family=FUENTE, size=12, color=t.MARFIL)),
        modebar=dict(bgcolor="rgba(0,0,0,0)", color=t.GRIS_OSCURO, activecolor=t.ORO))


def _figura(alto: int = 320, x: dict | None = None, y: dict | None = None, leyenda: bool = False,
            **diseno) -> go.Figure:
    """Figura vacía con el aspecto del tema activo; x e y: ejes (de _eje)."""
    lay = _diseno(alto, leyenda)
    lay["xaxis"] = x or _eje()
    lay["yaxis"] = y or _eje(rejilla=True)
    lay.update(diseno)
    return go.Figure(layout=lay, _validate=VALIDAR)


def trazo(i: int) -> str:
    return TRAZOS[(i // 8) % len(TRAZOS)]  # a partir de la 9.ª serie se distingue también por el trazo


def _estilo(fig: go.Figure, alto: int, leyenda: bool = False) -> go.Figure:
    """Aspecto del tema para una figura ya hecha (subgráficas); el resto se crean con _figura."""
    lay = _diseno(alto, leyenda)
    fig.update_layout(lay)
    eje = _eje()
    fig.update_xaxes(**eje)
    fig.update_yaxes(**{**eje, "showgrid": True})
    return fig


def _etiqueta(fig: go.Figure, x: float, y: float, texto: str, col: str | None = None, xref: str = "x",
              xanchor: str = "left", yanchor: str = "bottom", xshift: int = 3, yshift: int = 0) -> None:
    """Texto junto a una guía, un eje o una curva, sin caja."""
    fig.add_annotation(x=x, y=y, xref=xref, yref="y", text=texto, showarrow=False, xanchor=xanchor, yanchor=yanchor,
                       xshift=xshift, yshift=yshift, font=dict(family=FUENTE, size=11, color=col or tema().GRIS_FRIO))


def _guia(fig: go.Figure, x: float, y: float, etq_y: str | None = None, etq_x: str | None = None,
          col: str | None = None, ejes: str = "xy", arriba: bool = True) -> None:
    """Líneas guía punteadas del punto (x, y) hasta los ejes, con su cifra (si se da) junto al eje."""
    col = col or tema().GRIS_FRIO
    linea = dict(color=col, width=1, dash="dot")
    if "y" in ejes:
        fig.add_shape(type="line", x0=0, x1=x, y0=y, y1=y, xref="x", yref="y", line=linea, layer="below")
        if etq_y:
            _etiqueta(fig, 0, y, etq_y, col, yanchor="bottom" if arriba else "top")
    if "x" in ejes:
        fig.add_shape(type="line", x0=x, x1=x, y0=0, y1=y, xref="x", yref="y", line=linea, layer="below")
        if etq_x:
            _etiqueta(fig, x, 0, etq_x, col)


def _linea(fig: go.Figure, y: float, texto: str, col: str, col_texto: str, dash: str = "dash",
           ancho: float = 1.2) -> None:
    """Recta horizontal a todo lo ancho (un precio que vale para todo el eje), con su rótulo al final."""
    fig.add_hline(y=y, line=dict(color=col, width=ancho, dash=dash))
    _etiqueta(fig, 0.995, y, texto, col_texto, xref="paper", xanchor="right", xshift=0)


def _flecha(fig: go.Figure, x0: float, y0: float, x1: float, y1: float) -> None:
    """Flecha de latón del punto de comparación (hueco) al actual."""
    if math.hypot(x1 - x0, y1 - y0) <= 1e-9 * max(1.0, abs(x0), abs(y0)):
        return
    fig.add_annotation(x=x1, y=y1, ax=x0, ay=y0, xref="x", yref="y", axref="x", ayref="y", text="", showarrow=True,
                       arrowhead=2, arrowsize=1, arrowwidth=1.3, arrowcolor=tema().ORO, standoff=7, startstandoff=7)


def _punto(fig, x, y, nombre, hueco=False, col=None, tam=10):
    t = tema()
    fig.add_trace(go.Scatter(
        x=[x], y=[y], mode="markers", name=nombre, showlegend=False,
        marker=dict(size=tam, color=t.FONDO if hueco else (col or t.MARFIL), line=dict(color=t.GRIS if hueco else t.FONDO,
                                                                                     width=2)),
        hovertemplate=nombre + "<br>X = %{x:,.2f}<br>p = %{y:,.2f} €<extra></extra>"))


def _rotulo_curva(fig: go.Figure, xs, ys, texto: str, x_max: float, y_max: float, creciente: bool,
                  col: str | None = None, donde: float = 1.0) -> None:
    """Nombre de una curva junto a su tramo visible: debajo de una curva decreciente, encima (o a su izquierda, si
    sale por arriba) de una creciente, para no pisarla. `donde` (0-1): en qué parte del tramo visible, por la
    derecha (1 = al final); sirve para separar los rótulos de dos curvas que acaban juntas."""
    xs, ys = np.asarray(xs, float), np.asarray(ys, float)
    ok = np.isfinite(xs) & np.isfinite(ys) & (xs >= 0) & (xs <= x_max * 0.97) & (ys >= 0) & (ys <= y_max * 0.95)
    if not ok.any():
        return
    idx = np.nonzero(ok)[0]
    j = idx[np.argmin(np.abs(xs[idx] - donde * xs[idx].max()))]
    if not creciente:
        _etiqueta(fig, xs[j], ys[j], texto, col or tema().GRIS, xanchor="right", yanchor="top", xshift=-2, yshift=-5)
    elif ys[j] > 0.8 * y_max:
        _etiqueta(fig, xs[j], ys[j], texto, col or tema().GRIS, xanchor="right", yanchor="top", xshift=-8)
    else:
        _etiqueta(fig, xs[j], ys[j], texto, col or tema().GRIS, xanchor="right", yanchor="bottom", xshift=-2, yshift=5)


def _rotulo_area(fig: go.Figure, xs, ys, texto: str, x_max: float, y_max: float, minimo: float = 0.012) -> None:
    """Nombre de un área en su centro, si es lo bastante grande para que se lea."""
    x, y = np.asarray(xs, float), np.asarray(ys, float)
    cruz = x * np.roll(y, -1) - np.roll(x, -1) * y
    a = cruz.sum() / 2
    if abs(a) < minimo * x_max * y_max:
        return
    cx = ((x + np.roll(x, -1)) * cruz).sum() / (6 * a)
    cy = ((y + np.roll(y, -1)) * cruz).sum() / (6 * a)
    if 0 <= cx <= x_max and 0 <= cy <= y_max:
        fig.add_annotation(x=cx, y=cy, text=texto, showarrow=False, xanchor="center", yanchor="middle",
                           font=dict(family=FUENTE, size=11, color=tema().TEXTO))


def _rejilla_precios(m: Mercado, p_max: float, n: int = 1500) -> np.ndarray:
    """Precios para dibujar, con puntos a ambos lados de cada salto de la oferta."""
    base = np.linspace(0, p_max, n)
    saltos = np.array([e.umbral(m.plazo)[1] for e in m.empresas]
                      + [g.precio_reserva for g in m.grupos if math.isfinite(g.precio_reserva)])
    saltos = saltos[(saltos > 0) & (saltos < p_max)]
    return np.unique(np.concatenate([base, saltos, saltos * (1 - 1e-9)]))


def limites(m: Mercado, r: Resultado, *otros: Resultado | None) -> tuple[float, float]:
    """(X máximo, p máximo) razonables para los ejes."""
    todos = [x for x in (r, r.referencia, *otros) if x is not None]
    precios = [v for x in todos for v in (x.p_c, x.p_s)]
    finitos = [g.precio_reserva for g in m.grupos if math.isfinite(g.precio_reserva)]
    p_top = max(precios) if precios else 1.0
    p_max = max(p_top * 1.8, max(finitos, default=0.0))
    p_max = min(p_max, p_top * 3.0) if p_top > 0 else max(p_max, 1.0)
    x_max = 1.45 * max([v for x in todos for v in (x.X, x.X_prod)] + [1e-9])
    return x_max, p_max


def _figura_xp(x_max: float, p_max: float, alto: int, eje_y: bool = True, leyenda: bool = False) -> go.Figure:
    """Figura de cantidad (X) y precio (p)."""
    return _figura(alto, _eje("Cantidad", (0, x_max)), _eje("Precio (€)" if eje_y else None, (0, p_max), rejilla=True),
                   leyenda)


# =============================================================================
# Demanda y oferta agregadas
# =============================================================================
def demanda_agregada(m: Mercado, r: Resultado, base: Resultado | None = None, colores=None, alto: int = 320,
                     desglose: bool = False, eje_y: bool = True):
    """Demanda del mercado y lo que se compra. El precio sólo se rotula si difiere del de equilibrio (lo que paga el
    consumidor con un impuesto o una subvención); el desglose añade la demanda de cada grupo."""
    t = tema()
    x_max, p_max = limites(m, r, base)
    ps = _rejilla_precios(m, p_max)
    ps = ps[ps > 0]
    fig = _figura_xp(x_max, p_max, alto, eje_y)
    if desglose:
        for i, g in enumerate(m.grupos):
            Q = g.Q(ps)
            k = Q <= x_max * 1.05
            c = colores[i] if colores else color(i)
            fig.add_trace(go.Scatter(x=Q[k], y=ps[k], name=g.nombre, opacity=ATENUADA,
                                     line=dict(color=c, width=1.4, dash=trazo(i)),
                                     hovertemplate="Q = %{x:,.2f}<br>p = %{y:,.2f} €<extra>" + g.nombre + "</extra>"))
    D = m.D(ps)
    k = D <= x_max * 1.05
    fig.add_trace(go.Scatter(x=D[k], y=ps[k], name="Demanda agregada", line=dict(color=t.MARFIL, width=2.6),
                             hovertemplate="X = %{x:,.2f}<br>p = %{y:,.2f} €<extra>Demanda agregada</extra>"))
    cuna = abs(r.p_c - r.p_s) > 1e-9
    _guia(fig, r.X, r.p_c, f"paga {es(r.p_c)} €" if cuna else None, None, col=t.ORO)
    if base is not None:
        _punto(fig, base.X, base.p_c, "Antes", hueco=True)
        _flecha(fig, base.X, base.p_c, r.X, r.p_c)
    _punto(fig, r.X, r.p_c, "Compra", col=t.ORO)
    return fig


def oferta_agregada(m: Mercado, r: Resultado, base: Resultado | None = None, colores=None, alto: int = 320,
                    desglose: bool = False, eje_y: bool = True):
    """Oferta del mercado y lo que se produce. Se rotula el precio si difiere del que paga el consumidor y la
    cantidad si difiere de la vendida (compra pública); el desglose añade la oferta de cada tipo de empresa."""
    t = tema()
    x_max, p_max = limites(m, r, base)
    ps = _rejilla_precios(m, p_max)
    fig = _figura_xp(x_max, p_max, alto, eje_y)
    if desglose:
        for i, e in enumerate(m.empresas):
            Q = e.oferta_total(ps, m.plazo)
            k = Q <= x_max * 1.05
            nombre = e.nombre + (f" (×{e.n})" if e.n > 1 else "")
            c = colores[i] if colores else color(i)
            fig.add_trace(go.Scatter(x=Q[k], y=ps[k], name=nombre, opacity=ATENUADA,
                                     line=dict(color=c, width=1.4, dash=trazo(i)),
                                     hovertemplate="Q = %{x:,.2f}<br>p = %{y:,.2f} €<extra>" + nombre + "</extra>"))
    S = m.S(ps)
    k = S <= x_max * 1.05
    fig.add_trace(go.Scatter(x=S[k], y=ps[k], name="Oferta agregada", line=dict(color=t.MARFIL, width=2.6),
                             hovertemplate="X = %{x:,.2f}<br>p = %{y:,.2f} €<extra>Oferta agregada</extra>"))
    cuna = abs(r.p_c - r.p_s) > 1e-9
    aparte = abs(r.X_prod - r.X) > 1e-9 * max(1.0, r.X)
    _guia(fig, r.X_prod, r.p_s, f"recibe {es(r.p_s)} €" if cuna else None,
          f"producen {es(r.X_prod, 1)}" if aparte else None, col=t.ORO)
    if base is not None:
        _punto(fig, base.X_prod, base.p_s, "Antes", hueco=True)
        _flecha(fig, base.X_prod, base.p_s, r.X_prod, r.p_s)
    _punto(fig, r.X_prod, r.p_s, "Producción", col=t.ORO)
    return fig


# =============================================================================
# Equilibrio y excedentes
# =============================================================================
def _inversas(m: Mercado, p_max: float):
    ps = _rejilla_precios(m, max(p_max * 4, 1.0), 6000)
    S = np.maximum.accumulate(m.S(ps))
    D = m.D(ps)
    orden = np.argsort(D)
    cmg = lambda x: np.interp(x, S, ps)  # noqa: E731  CMg de la industria (inversa de la oferta)
    P = lambda x: np.interp(x, D[orden], ps[orden])  # noqa: E731  inversa de la demanda
    return ps, S, D, cmg, P


def equilibrio(m: Mercado, r: Resultado, iv, alto: int = 320, eje_y: bool = True) -> go.Figure:
    """Demanda, oferta y excedentes, con el nombre de cada curva y de cada área sobre la propia figura."""
    t = tema()
    x_max, p_max = limites(m, r)
    ref = r.referencia or r
    ps, S, D, cmg, P = _inversas(m, p_max)
    fig = _figura_xp(x_max, p_max, alto, eje_y)

    def area(xs, sup, inf, col, nombre, rotulo, valor):
        px, py = np.concatenate([xs, xs[::-1]]), np.concatenate([sup, inf[::-1]])
        fig.add_trace(go.Scatter(x=px, y=py, fill="toself", fillcolor=col, line=dict(width=0), name=nombre,
                                 mode="lines", hoveron="fills", hoverinfo="text",
                                 text=f"{nombre}: {es(valor)} €" if valor is not None else nombre))
        if rotulo:
            _rotulo_area(fig, px, np.minimum(py, p_max), rotulo, x_max, p_max)

    if r.X > 0:
        xa = np.linspace(0, r.X, 300)
        area(xa, np.minimum(P(xa), p_max * 1.5), np.full_like(xa, r.p_c), t.AREA["EC"], "Excedente del consumidor",
             "EC", r.EC)
    if r.X_prod > 0:
        xb = np.linspace(0, r.X_prod, 300)
        area(xb, np.full_like(xb, r.p_s), np.minimum(cmg(xb), r.p_s), t.AREA["EP"], "Excedente del productor",
             "EP", r.EP)
    if abs(r.p_c - r.p_s) > 1e-9 and r.X > 0:
        xa = np.linspace(0, r.X, 2)
        recauda = r.p_c > r.p_s
        area(xa, np.full_like(xa, max(r.p_c, r.p_s)), np.full_like(xa, min(r.p_c, r.p_s)), t.AREA["estado"],
             "Recaudación" if recauda else "Coste de la subvención", "Recaudación" if recauda else "Subvención",
             abs(r.p_c - r.p_s) * r.X)
    if abs(r.X - ref.X) > 1e-9 * max(1.0, ref.X):
        a, b = sorted((r.X, ref.X))
        xd = np.linspace(a, b, 200)
        area(xd, np.maximum(P(xd), cmg(xd)), np.minimum(P(xd), cmg(xd)), t.AREA["perdida"], "Pérdida irrecuperable",
             "", None)
    if r.X_prod > r.X + 1e-9 * max(1.0, r.X):
        # compra pública: lo que se produce y nadie consume cuesta lo que hay bajo la oferta, y no vale nada
        xw = np.linspace(r.X, r.X_prod, 200)
        area(xw, cmg(xw), np.zeros_like(xw), t.AREA["perdida"], "Coste de lo que no se consume", "", None)

    k = D <= x_max * 1.05
    fig.add_trace(go.Scatter(x=D[k], y=ps[k], name="Demanda", line=dict(color=t.MARFIL, width=2.4),
                             hovertemplate="X = %{x:,.2f}<br>p = %{y:,.2f} €<extra>Demanda</extra>"))
    _rotulo_curva(fig, D[k], ps[k], "Demanda", x_max, p_max, creciente=False)
    k = (S <= x_max * 1.05) & (ps <= p_max * 1.2)
    fig.add_trace(go.Scatter(x=S[k], y=ps[k], name="Oferta", line=dict(color=t.ESMERALDA, width=2.4),
                             hovertemplate="X = %{x:,.2f}<br>CMg = %{y:,.2f} €<extra>Oferta</extra>"))
    _rotulo_curva(fig, S[k], ps[k], "Oferta", x_max, p_max, creciente=True)
    if iv.k != 1 or iv.d != 0:
        pc = iv.p_consumidor(ps)
        k = (S <= x_max * 1.05) & (pc <= p_max * 1.2)
        fig.add_trace(go.Scatter(x=S[k], y=pc[k], name="Oferta vista por el consumidor",
                                 line=dict(color=t.ACERO, width=1.6, dash="dash"),
                                 hovertemplate="X = %{x:,.2f}<br>p consumidor = %{y:,.2f} €<extra>Oferta vista por "
                                               "el consumidor</extra>"))
        _rotulo_curva(fig, S[k], pc[k], "con impuesto" if r.p_c > r.p_s else "con subvención", x_max, p_max,
                      creciente=True, donde=0.62)
    for valor, nombre in ((iv.precio_maximo, "precio máximo"), (iv.precio_minimo, "precio mínimo")):
        if valor is not None:
            _linea(fig, valor, f"{nombre} {es(valor)} €", t.ROJO, t.ROJO_CLARO, dash="dot", ancho=1.3)
    if iv.cuota is not None:
        fig.add_vline(x=iv.cuota, line=dict(color=t.ROJO, width=1.3, dash="dot"), annotation_text=f"cuota {es(iv.cuota, 1)}",
                      annotation_position="top right", annotation_font=dict(family=FUENTE, size=11, color=t.ROJO_CLARO))
    # equilibrio: punto de latón con sus guías; si hay cuña fiscal o compra pública, también el del productor
    cuna = abs(r.p_c - r.p_s) > 1e-9
    aparte = abs(r.X_prod - r.X) > 1e-9 * max(1.0, r.X)
    _guia(fig, r.X, r.p_c, ("paga " if cuna else "p* ") + es(r.p_c), ("X " if cuna or aparte else "X* ") + es(r.X, 1),
          col=t.ORO)
    if cuna or aparte:
        _guia(fig, r.X_prod, r.p_s, ("recibe " + es(r.p_s)) if cuna else None,
              ("producen " + es(r.X_prod, 1)) if aparte else None, col=t.ESMERALDA,
              ejes=("y" if cuna else "") + ("x" if aparte else ""), arriba=False)
    if abs(ref.X - r.X) + abs(ref.p_c - r.p_c) > 1e-9:
        _punto(fig, ref.X, ref.p_c, "Sin medidas", hueco=True)
        _etiqueta(fig, ref.X, ref.p_c, "sin medidas", t.GRIS, xshift=8, yshift=2)
    _punto(fig, r.X, r.p_c, "Consumidor" if cuna else "Equilibrio", col=t.ORO)
    if cuna or aparte:
        _punto(fig, r.X_prod, r.p_s, "Productor", col=t.ESMERALDA, tam=9)
    return fig


def comparar_equilibrios(mA: Mercado, rA: Resultado, mB: Mercado, rB: Resultado, alto: int = 420) -> go.Figure:
    """Demanda y oferta de los escenarios A (continuas) y B (discontinuas), con sus equilibrios."""
    t = tema()
    xA, pA = limites(mA, rA, rB)
    xB, pB = limites(mB, rB, rA)
    x_max, p_max = max(xA, xB), max(pA, pB)
    fig = _figura_xp(x_max, p_max, alto, leyenda=True)
    for m, r, nombre, dash in ((mA, rA, "A", "solid"), (mB, rB, "B", "dash")):
        ps = _rejilla_precios(m, p_max)
        D, S = m.D(ps), m.S(ps)
        k = D <= x_max * 1.05
        fig.add_trace(go.Scatter(x=D[k], y=ps[k], name=f"Demanda {nombre}", line=dict(color=t.MARFIL, width=2.2, dash=dash),
                                 hovertemplate="X = %{x:,.2f}<br>p = %{y:,.2f} €<extra>Demanda " + nombre + "</extra>"))
        k = S <= x_max * 1.05
        fig.add_trace(go.Scatter(x=S[k], y=ps[k], name=f"Oferta {nombre}", line=dict(color=t.ESMERALDA, width=2.2, dash=dash),
                                 hovertemplate="X = %{x:,.2f}<br>p = %{y:,.2f} €<extra>Oferta " + nombre + "</extra>"))
        _guia(fig, r.X, r.p_c, f"{nombre} {es(r.p_c)} €", None, col=t.ORO, arriba=nombre == "A")
        fig.add_trace(go.Scatter(x=[r.X], y=[r.p_c], mode="markers+text", text=[nombre], textposition="top right",
                                 textfont=dict(family=FUENTE, color=t.ORO_CLARO, size=12), showlegend=False,
                                 marker=dict(size=10, color=t.ORO if nombre == "A" else t.FONDO,
                                             line=dict(color=t.ORO, width=2)),
                                 hovertemplate=f"Escenario {nombre}<br>X = %{{x:,.2f}}<br>p = %{{y:,.2f}} €<extra></extra>"))
    return fig


# =============================================================================
# Escalera de costes y cascada de bienestar
# =============================================================================
def escalera(r: Resultado, plazo: str, colores: list[str], alto: int = 330) -> go.Figure:
    """Cada tipo de empresa es un bloque: ancho = lo que producen todas sus copias, alto = su coste medio.
    Entre el bloque y el precio del productor, el beneficio (o la pérdida). Rayadas en lacre, las que no producen, a la
    altura del precio que necesitarían. Los bloques llevan el color de su empresa, apagado: identifican, no gritan."""
    t = tema()
    bloques = []
    for i, re in enumerate(r.empresas):
        e = re.empresa
        if re.activa and re.q > 0:
            bloques.append(dict(i=i, activa=True, h=(re.CV + re.CF_pagado) / re.q, w=e.n * re.q, re=re))
        else:
            q_u, p_u = e.umbral(plazo)
            bloques.append(dict(i=i, activa=False, h=p_u, w=e.n * q_u, re=re))
    total = sum(b["w"] for b in bloques if b["activa"]) or 1.0
    for b in bloques:
        if not b["activa"]:
            b["w"] = min(max(b["w"], 0.035 * total), 0.2 * total)
    bloques.sort(key=lambda b: (not b["activa"], b["h"]))
    hueco = 0.004 * total
    x = 0.0
    for b in bloques:
        b["x0"] = x
        x += b["w"] + hueco
    p = r.p_s
    y_max = max(p * 1.35, max((b["h"] for b in bloques if b["activa"]), default=p) * 1.12, 1.0)
    y_max = min(y_max, max(p, 1.0) * 2.6)
    fig = _figura(alto, _eje("Producción acumulada", (0, max(x, 1e-9))),
                  _eje("Coste medio (€ por unidad)", (0, y_max), rejilla=True),
                  barmode="overlay", bargap=0, uniformtext=dict(minsize=10, mode="hide"))
    for b in bloques:
        re, e = b["re"], b["re"].empresa
        nombre = e.nombre + (f" (×{e.n})" if e.n > 1 else "")
        centro, alto_b = b["x0"] + b["w"] / 2, min(b["h"], y_max * 0.995)
        if b["activa"]:
            texto = (f"<b>{nombre}</b><br>producen {es(e.n * re.q)} u ({es(re.q)} cada una)<br>"
                     f"coste medio {es(b['h'])} €<br>beneficio total {es(e.n * re.beneficio)} €")
            fig.add_trace(go.Bar(x=[centro], y=[alto_b], width=[b["w"]],
                                 marker=dict(color=colores[b["i"]], opacity=t.OPACIDAD_BLOQUE, line_width=0),
                                 text=[e.nombre], textposition="inside", insidetextanchor="end", textangle=0,
                                 textfont=dict(size=11, color=t.MARFIL), hovertemplate=texto + "<extra></extra>"))
            if abs(p - b["h"]) > 1e-9:
                gana = p >= b["h"]
                fig.add_trace(go.Bar(
                    x=[centro], y=[abs(p - min(b["h"], y_max))], base=[min(p, b["h"])], width=[b["w"]],
                    marker=dict(color=t.BENEFICIO if gana else t.PERDIDA,
                                pattern=dict(shape="/" if gana else "x", fgcolor=t.BENEFICIO_TRAMA if gana else t.ROJO,
                                             size=6, solidity=0.15),
                                line_width=0),
                    hovertemplate=texto + "<extra></extra>"))
        else:
            texto = (f"<b>{nombre}</b><br>no produce: necesita un precio de {es(b['h'])} €<br>"
                     f"({'mín. CVMe' if plazo == 'corto' else 'mín. CMe'})")
            fig.add_trace(go.Bar(x=[centro], y=[alto_b], width=[b["w"]],
                                 marker=dict(color=t.INACTIVA, pattern=dict(shape="/", fgcolor=t.PERDIDA_TRAMA, size=6),
                                             line=dict(color=t.ROJO, width=1)),
                                 hovertemplate=texto + "<extra></extra>"))
    _linea(fig, p, f"precio del productor {es(p)} €", t.MARFIL, t.MARFIL)
    return fig


def cascada(base: Resultado, r: Resultado, nombre_base: str, nombre_r: str, alto: int = 330) -> go.Figure:
    """Del excedente total de `base` al de `r`: cambio del consumidor, del productor y saldo del Estado.
    Los cambios nulos no llevan cifra."""
    t = tema()
    pasos = [("Δ consumidor", r.EC - base.EC, t.ORO), ("Δ productor", r.EP - base.EP, t.ESMERALDA),
             ("Δ Estado", r.saldo_estado - base.saldo_estado, t.ACERO)]
    xs = [nombre_base] + [p[0] for p in pasos] + [nombre_r]
    # todas las etiquetas en la misma escala (miles si el total es grande), para que se lean juntas
    en_miles = max(abs(base.ET), abs(r.ET)) >= 1e4
    nulo = 1e-9 * max(1.0, abs(base.ET))

    def etq(v: float, signo: bool = False) -> str:
        if signo and abs(v) <= nulo:
            return ""
        t_ = es(v / 1e3, 1) + " k" if en_miles else es(v, 0 if abs(v) >= 100 else 2)
        return ("+" + t_) if signo and v > 0 and not t_.startswith("−") else t_

    cifras = dict(family=FUENTE, size=11.5, color=t.MARFIL)
    acumulado = [base.ET]
    for _, d, _ in pasos:
        acumulado.append(acumulado[-1] + d)
    tope = max(acumulado + [r.ET, base.ET])
    suelo = min(acumulado + [r.ET, base.ET, 0.0])
    fig = _figura(alto, _eje(None, None, type="category", categoryorder="array", categoryarray=xs,
                             tickfont=dict(size=11.5, color=t.TEXTO)),
                  _eje("Excedente total (€)", (suelo * 1.1, tope * 1.18 if tope > 0 else 1.0), rejilla=True),
                  barmode="overlay", bargap=0.38)
    fig.add_trace(go.Bar(x=[nombre_base], y=[base.ET], marker=dict(color=t.BARRA, line_width=0),
                         text=[etq(base.ET)], textposition="outside", textfont=cifras,
                         hovertemplate=f"Excedente total {nombre_base}: {es(base.ET)} €<extra></extra>"))
    nivel, niveles = base.ET, [base.ET]
    for nombre, d, col in pasos:
        fig.add_trace(go.Bar(x=[nombre], y=[abs(d)], base=[nivel if d >= 0 else nivel + d],
                             marker=dict(color=col, opacity=0.85, line_width=0), text=[etq(d, signo=True)],
                             textposition="outside", textfont=cifras,
                             hovertemplate=f"{nombre}: {es(d)} €<extra></extra>"))
        nivel += d
        niveles.append(nivel)
    fig.add_trace(go.Bar(x=[nombre_r], y=[r.ET], marker=dict(color=t.BARRA, line_width=0),
                         text=[etq(r.ET)], textposition="outside", textfont=cifras,
                         hovertemplate=f"Excedente total {nombre_r}: {es(r.ET)} €<extra></extra>"))
    dif = base.ET - r.ET
    if abs(dif) > 1e-6 * max(1.0, abs(base.ET)):
        fig.add_trace(go.Bar(x=[nombre_r], y=[abs(dif)], base=[min(r.ET, base.ET)],
                             marker=dict(color=t.PERDIDA if dif > 0 else t.GANANCIA,
                                         line=dict(color=t.ROJO if dif > 0 else t.ESMERALDA, width=1)),
                             hovertemplate=("Pérdida" if dif > 0 else "Ganancia") + f" de bienestar: {es(abs(dif))} €<extra></extra>"))
        fig.add_annotation(x=nombre_r, y=max(r.ET, base.ET), yshift=22, showarrow=False,
                           text=("pérdida " if dif > 0 else "ganancia ") + etq(abs(dif)),
                           font=dict(family=FUENTE, size=11.5, color=t.ROJO_CLARO if dif > 0 else t.VERDE_CLARO))
    for i, v in enumerate(niveles):  # conectores entre barras
        fig.add_shape(type="line", x0=i + 0.4, x1=i + 0.6, y0=v, y1=v, xref="x", yref="y",
                      line=dict(color=t.EJE, width=1, dash="dot"))
    return fig


# =============================================================================
# Fichas: costes de una empresa, comparativa y demanda de un grupo
# =============================================================================
def costes_empresa(e: Empresa, plazo: str, p_s: float | None = None, q: float | None = None, col: str | None = None,
                   alto: int = 380) -> go.Figure:
    t = tema()
    col = col or t.ORO
    qc, pc = e.minimo_CVMe()
    qr, pr = e.minimo_CMe()
    q_eq = q or 0.0
    q_max = min(e.cap, max(2.2 * max(qr, qc, q_eq, 1e-9), float(e.q_cmg(max(3 * pr, 1.0))) * 1.2, 5.0))
    xs = np.linspace(q_max / 2000, q_max, 600)
    cmg, cvme, cme, cfme = (np.asarray(f(xs), dtype=float) for f in (e.CMg, e.CVMe, e.CMe, e.CFMe))
    y_max = max(1.0, 2.2 * max(pr, pc, p_s or 0.0))
    # la leyenda va debajo del título del eje: en gráficas bajas hace falta más separación relativa
    fig = _figura(alto, _eje("q (producción de una empresa)", (0, q_max)), _eje("€ por unidad", (0, y_max), rejilla=True),
                  leyenda=True)
    fig.layout.legend.y = -min(0.32, 50 / max(alto - 140, 100))
    if p_s is not None and q_eq > 0:
        c_me = float(e.CMe(q_eq))
        gana = p_s >= c_me
        fig.add_trace(go.Scatter(x=[0, q_eq, q_eq, 0, 0], y=[c_me, c_me, p_s, p_s, c_me], fill="toself",
                                 fillcolor=t.BENEFICIO if gana else t.PERDIDA, line=dict(width=0), mode="lines",
                                 hoverinfo="skip", name="Beneficio" if gana else "Pérdida"))
    for ys, nombre, estilo in ((cmg, "CMg", dict(color=col, width=2.6)),
                               (cme, "CMe", dict(color=t.MARFIL, width=2.1)),
                               (cvme, "CVMe", dict(color=t.GRIS, width=1.7, dash="dash")),
                               (cfme, "CFMe", dict(color=t.EJE, width=1.3, dash="dot"))):
        if nombre == "CFMe" and e.CF <= 0:
            continue
        fig.add_trace(go.Scatter(x=xs, y=ys, name=nombre, line=estilo,
                                 hovertemplate="q = %{x:,.2f}<br>" + nombre + " = %{y:,.2f} €<extra></extra>"))
    # mínimos: el umbral de rentabilidad (CMe) nunca está por debajo del cierre (CVMe): su cifra va encima de su
    # guía y la del cierre debajo, para que no se pisen
    _guia(fig, qc, pc, f"cierre {es(pc)}", ejes="y", arriba=False)
    fig.add_trace(go.Scatter(x=[qc], y=[pc], mode="markers", name="Precio de cierre (mín. CVMe)", showlegend=False,
                             marker=dict(size=9, color=t.FONDO, line=dict(color=t.GRIS_FRIO, width=2)),
                             hovertemplate="Precio de cierre: mín. CVMe = %{y:,.2f} € en q = %{x:,.2f}<extra></extra>"))
    if e.CF > 0:
        _guia(fig, qr, pr, f"umbral {es(pr)}", ejes="y")
        fig.add_trace(go.Scatter(x=[qr], y=[pr], mode="markers", name="Umbral de rentabilidad (mín. CMe)",
                                 showlegend=False, marker=dict(size=9, color=t.MARFIL, line=dict(color=t.FONDO, width=1.5)),
                                 hovertemplate="Umbral de rentabilidad: mín. CMe = %{y:,.2f} € en q = %{x:,.2f}"
                                               "<extra></extra>"))
    if p_s is not None:
        _linea(fig, p_s, f"p {es(p_s)} €", t.ORO, t.ORO_CLARO)
        if q_eq > 0:
            _guia(fig, q_eq, p_s, None, f"q* {es(q_eq)}", col=t.ORO, ejes="x")
            fig.add_trace(go.Scatter(x=[q_eq], y=[p_s], mode="markers", name="Producción en el equilibrio",
                                     showlegend=False, marker=dict(size=11, color=t.ORO, line=dict(color=t.FONDO, width=2)),
                                     hovertemplate="q = %{x:,.2f}<br>p = %{y:,.2f} €<extra></extra>"))
    if math.isfinite(e.cap) and e.cap <= q_max * 1.01:
        fig.add_vline(x=e.cap, line=dict(color=t.ROJO, width=1.2, dash="dot"), annotation_text="capacidad",
                      annotation_position="top left", annotation_font=dict(family=FUENTE, size=11, color=t.ROJO_CLARO))
    return fig


def costes_comparados(empresas: list[Empresa], p_s: float | None, colores: list[str], alto: int = 380) -> go.Figure:
    t = tema()
    fig = make_subplots(1, 2, subplot_titles=("Coste marginal (CMg)", "Coste medio (CMe)"), horizontal_spacing=0.07,
                        figure=go.Figure(_validate=VALIDAR))
    fig.update_annotations(font=dict(family=FUENTE, size=12, color=t.TEXTO))
    q_max = max([min(e.cap, 2.2 * max(e.minimo_CMe()[0], e.minimo_CVMe()[0],
                                      float(e.q_cmg(max(2 * e.minimo_CMe()[1], 1.0))), 5.0)) for e in empresas] or [10.0])
    xs = np.linspace(q_max / 2000, q_max, 500)
    y_max = 1.0
    for i, e in enumerate(empresas):
        m = xs <= e.cap
        cmg, cme = np.asarray(e.CMg(xs[m]), float), np.asarray(e.CMe(xs[m]), float)
        y_max = max(y_max, 2.0 * e.minimo_CMe()[1])
        for col, ys in ((1, cmg), (2, cme)):
            fig.add_trace(go.Scatter(x=xs[m], y=ys, name=e.nombre, legendgroup=e.nombre, showlegend=col == 1,
                                     line=dict(color=colores[i], width=1.9, dash=trazo(i)),
                                     hovertemplate="q = %{x:,.2f}<br>%{y:,.2f} €<extra>" + e.nombre + "</extra>"), 1, col)
        qr, pr = e.minimo_CMe()
        fig.add_trace(go.Scatter(x=[qr], y=[pr], mode="markers", legendgroup=e.nombre, showlegend=False,
                                 marker=dict(size=8, color=colores[i], line=dict(color=t.FONDO, width=1.5)),
                                 hovertemplate="mín. CMe = %{y:,.2f} € en q = %{x:,.2f}<extra>" + e.nombre + "</extra>"), 1, 2)
    if p_s is not None:
        for c in (1, 2):
            fig.add_hline(y=p_s, line=dict(color=t.ORO, width=1, dash="dash"), row=1, col=c,
                          annotation_text=f"p {es(p_s)} €", annotation_position="top right",
                          annotation_font=dict(family=FUENTE, size=11, color=t.ORO_CLARO))
    _estilo(fig, alto, leyenda=True)
    fig.update_layout(margin=dict(t=30))
    fig.update_xaxes(title_text="q (una empresa)", range=[0, q_max])
    fig.update_yaxes(title_text="€ por unidad", range=[0, y_max])
    return fig


def demanda_grupo(g: Grupo, p_c: float, col: str | None = None, alto: int = 340) -> go.Figure:
    """Demanda de un consumidor del grupo, con lo que compra al precio de mercado."""
    t = tema()
    p_res = g.precio_reserva if math.isfinite(g.precio_reserva) else max(3 * p_c, 1.0)
    p_max = max(p_res * 1.05, p_c * 1.3, 1.0)
    ps = np.linspace(p_max / 3000, p_max, 1500)
    q = g.q(ps)
    q_c = float(g.q(p_c))
    x_max = max(1.4 * q_c, float(g.q(p_c * 0.4)) if p_c > 0 else 1.0, 1e-9)
    fig = _figura(alto, _eje("q (unidades por consumidor)", (0, x_max)), _eje("Precio (€)", (0, p_max), rejilla=True))
    k = q <= x_max * 1.05
    fig.add_trace(go.Scatter(x=q[k], y=ps[k], name="Demanda de un consumidor", line=dict(color=col or t.ORO, width=2.6),
                             hovertemplate="q = %{x:,.3f}<br>p = %{y:,.2f} €<extra></extra>"))
    _guia(fig, q_c, p_c, f"p {es(p_c)} €", f"q {es(q_c, 3)}", col=t.ORO)
    _punto(fig, q_c, p_c, "Compra de cada consumidor", col=t.ORO)
    return fig
