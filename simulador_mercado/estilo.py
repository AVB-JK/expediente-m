"""Aspecto «Expediente M»: temas (oscuro y claro), hoja de estilos, pantalla de entrada y piezas HTML.

La aplicación se presenta como un expediente impreso: se separa con espacio más que con líneas, latón mate sólo para
el equilibrio y la selección activa, tinta fuerte para las cifras clave, gris para lo secundario y lacre apagado sólo
para lo crítico. Hay dos temas con la misma estructura: grafito cálido (oscuro) y papel (claro). El tema activo se
elige por sesión con usar_tema(); colores y hoja de estilos se leen de tema() en el momento de dibujar.

La pantalla de entrada conserva su propia puesta en escena (oro y máquina de escribir), igual en los dos temas.
Todo es HTML y CSS (sin JavaScript, salvo la tecla Intro de la pantalla de entrada). Las animaciones se desactivan
si el sistema pide reducir el movimiento.
"""
from __future__ import annotations

import math
from contextvars import ContextVar
from dataclasses import dataclass, field
from html import escape
from urllib.parse import quote

from . import emblema as _em

SANS = '"IBM Plex Sans", "Segoe UI", sans-serif'
MONO = '"IBM Plex Mono", Consolas, monospace'


def _svg_uri(svg: str) -> str:
    return "data:image/svg+xml," + quote(svg, safe="")


def _grano(r: float, g: float, b: float) -> str:
    """Grano de papel: motas de un color muy tenues sobre toda la pantalla."""
    return _svg_uri("<svg xmlns='http://www.w3.org/2000/svg' width='180' height='180'><filter id='n'>"
                    "<feTurbulence type='fractalNoise' baseFrequency='.8' numOctaves='3' stitchTiles='stitch'/>"
                    f"<feColorMatrix values='0 0 0 0 {r} 0 0 0 0 {g} 0 0 0 0 {b} 0 0 0 .7 0'/></filter>"
                    "<rect width='100%' height='100%' filter='url(#n)'/></svg>")


# =============================================================================
# Temas
# =============================================================================
@dataclass
class Tema:
    """Colores de un tema. Contraste del texto (WCAG) sobre FONDO y PANEL en los comentarios de cada tema."""
    nombre: str
    oscuro: bool
    FONDO: str
    PANEL: str  # controles y desplegables
    PANEL2: str  # cabeceras de tabla, código
    BORDE: str
    BORDE2: str
    FILETE: str
    MARFIL: str  # tinta fuerte: cifras clave y curvas principales
    TEXTO: str
    GRIS: str  # secundario
    GRIS_OSCURO: str  # terciario
    GRIS_FRIO: str  # ejes
    ORO: str  # latón: líneas, puntos, selección
    ORO_CLARO: str  # latón para texto
    ROJO: str  # lacre: líneas y rellenos
    ROJO_CLARO: str  # lacre para texto
    VERDE_CLARO: str  # lo que mejora (texto)
    PALETA: tuple  # empresas y grupos; validada para daltonismo sobre FONDO; sin rojo (reservado)
    # gráficas
    REJILLA: str
    EJE: str
    ESMERALDA: str  # oferta del mercado
    ACERO: str  # lo que ve el consumidor o paga el Estado
    BARRA: str  # totales de la cascada
    INACTIVA: str  # bloque de una empresa que no produce
    AREA: dict
    BENEFICIO: str  # relleno de beneficio (escalera, ficha)
    BENEFICIO_TRAMA: str
    PERDIDA: str  # relleno de pérdida (escalera, ficha, cascada)
    PERDIDA_TRAMA: str
    GANANCIA: str
    OPACIDAD_BLOQUE: float  # bloques de la escalera: color de la empresa, apagado
    # superficie
    VINETA: str  # borde del degradado del fondo
    GRANO: str
    OPACIDAD_GRANO: float
    SELECCION: str
    SELECCION_TEXTO: str
    PLANTILLA: str  # plantilla base de Plotly: "none" (todos los colores van explícitos; aplicar
    # "plotly_dark" costaba ~80 ms por figura)
    config: dict = field(default_factory=dict)  # opciones [theme] de Streamlit


def _config(t: Tema, base: str, violeta: str, naranja: str, borde_tabla: str) -> dict:
    """Opciones [theme] de Streamlit para un tema (las tipografías y radios no cambian: van en config.toml)."""
    return {"base": base, "primaryColor": t.ORO, "backgroundColor": t.FONDO, "secondaryBackgroundColor": t.PANEL,
            "textColor": t.TEXTO, "linkColor": t.ORO_CLARO, "borderColor": t.BORDE,
            "dataframeBorderColor": borde_tabla, "dataframeHeaderBackgroundColor": t.PANEL2,
            "dataframeHeaderTextColor": t.GRIS, "codeTextColor": t.ORO_CLARO, "codeBackgroundColor": t.PANEL2,
            "redColor": t.ROJO, "redTextColor": t.ROJO_CLARO, "greenColor": t.ESMERALDA,
            "greenTextColor": t.VERDE_CLARO, "yellowColor": t.ORO, "yellowTextColor": t.ORO_CLARO,
            "blueColor": t.ACERO, "violetColor": violeta, "orangeColor": naranja, "grayTextColor": t.GRIS,
            "chartCategoricalColors": list(t.PALETA)}


# Grafito cálido. Texto sobre FONDO / PANEL: MARFIL 14,1 / 12,8 · TEXTO 12,2 / 11,0 · GRIS 6,9 / 6,2 ·
# GRIS_OSCURO 5,5 / 4,9 · GRIS_FRIO 6,3 / 5,7 · ORO_CLARO 9,1 / 8,2 · ROJO_CLARO 5,2 / 4,7 · VERDE_CLARO 7,3 / 6,7.
OSCURO = Tema(
    nombre="oscuro", oscuro=True,
    FONDO="#1A1917", PANEL="#24231F", PANEL2="#201F1C", BORDE="#3A3732", BORDE2="#4E4A43", FILETE="#2E2C28",
    MARFIL="#EDE6D6", TEXTO="#DDD6C7", GRIS="#A8A194", GRIS_OSCURO="#968F82", GRIS_FRIO="#959CA3",
    ORO="#B89A5E", ORO_CLARO="#D2B77E", ROJO="#B4493D", ROJO_CLARO="#D86C5E", VERDE_CLARO="#7FB394",
    PALETA=("#C29733", "#5788C7", "#3CA977", "#8E62BC", "#CA6B3D", "#25A4B1", "#95A548", "#BF6AA5"),
    REJILLA="#2B2925", EJE="#6E737A", ESMERALDA="#79AE8E", ACERO="#7F9CC4", BARRA="#4F4C46", INACTIVA="#2A2D31",
    AREA={"EC": "rgba(184,154,94,0.22)", "EP": "rgba(121,174,142,0.18)", "estado": "rgba(127,156,196,0.20)",
          "perdida": "rgba(180,73,61,0.45)"},
    BENEFICIO="rgba(237,230,214,0.06)", BENEFICIO_TRAMA="rgba(237,230,214,0.36)",
    PERDIDA="rgba(180,73,61,0.30)", PERDIDA_TRAMA="rgba(180,73,61,0.6)", GANANCIA="rgba(121,174,142,0.28)",
    OPACIDAD_BLOQUE=0.5,
    VINETA="#131210", GRANO=_grano(1, .95, .85), OPACIDAD_GRANO=0.035,
    SELECCION="rgba(184,154,94,.35)", SELECCION_TEXTO="#FFFFFF", PLANTILLA="none")
OSCURO.config = _config(OSCURO, "dark", "#8E62BC", "#CA6B3D", "#34322D")

# Papel. Texto sobre FONDO / PANEL: MARFIL 14,5 / 12,9 · TEXTO 12,2 / 10,8 · GRIS 6,3 / 5,6 · GRIS_OSCURO 5,1 / 4,6 ·
# GRIS_FRIO 5,5 / 4,9 · ORO_CLARO 5,7 / 5,1 · ROJO_CLARO 6,4 / 5,7 · VERDE_CLARO 5,5 / 4,9.
CLARO = Tema(
    nombre="claro", oscuro=False,
    FONDO="#F2EEE5", PANEL="#E7E1D4", PANEL2="#ECE7DC", BORDE="#CFC8B9", BORDE2="#B5AD9C", FILETE="#DED8CB",
    MARFIL="#1F1D1A", TEXTO="#2E2B26", GRIS="#5C564C", GRIS_OSCURO="#665F53", GRIS_FRIO="#596069",
    ORO="#86662A", ORO_CLARO="#765820", ROJO="#A8402F", ROJO_CLARO="#983423", VERDE_CLARO="#2D6B48",
    PALETA=("#A67C1A", "#3F6FB0", "#2B8A5E", "#7B52AB", "#B85A2A", "#0E89A3", "#86881A", "#A9518C"),
    REJILLA="#E3DDD0", EJE="#8A8377", ESMERALDA="#3C7B58", ACERO="#46689A", BARRA="#C4BCAC", INACTIVA="#DCD7CD",
    AREA={"EC": "rgba(134,102,42,0.20)", "EP": "rgba(60,123,88,0.17)", "estado": "rgba(70,104,154,0.17)",
          "perdida": "rgba(168,64,47,0.34)"},
    BENEFICIO="rgba(31,29,26,0.04)", BENEFICIO_TRAMA="rgba(31,29,26,0.28)",
    PERDIDA="rgba(168,64,47,0.20)", PERDIDA_TRAMA="rgba(168,64,47,0.6)", GANANCIA="rgba(60,123,88,0.22)",
    OPACIDAD_BLOQUE=0.5,
    VINETA="#E6E0D3", GRANO=_grano(.2, .17, .12), OPACIDAD_GRANO=0.06,
    SELECCION="rgba(134,102,42,.25)", SELECCION_TEXTO="#1F1D1A", PLANTILLA="none")
CLARO.config = _config(CLARO, "light", "#7B52AB", "#B85A2A", "#D6CFC1")

TEMAS = {"oscuro": OSCURO, "claro": CLARO}
_ACTIVO: ContextVar[Tema] = ContextVar("tema_expediente_m", default=OSCURO)


def usar_tema(nombre: str) -> Tema:
    """Tema de lo que se dibuje a partir de ahora en esta sesión (cada ejecución del guion lo fija al empezar)."""
    t = TEMAS.get(nombre, OSCURO)
    _ACTIVO.set(t)
    return t


def tema() -> Tema:
    return _ACTIVO.get()


def color(i: int) -> str:
    """Color de la empresa o grupo i (en orden fijo; el mismo índice, el mismo tono en los dos temas)."""
    p = tema().PALETA
    return p[i % len(p)]


# tinta de sello: máscara con huecos irregulares, como un tampón con poca tinta (sello de la portada)
TINTA = _svg_uri("<svg xmlns='http://www.w3.org/2000/svg' width='240' height='100'><filter id='t'>"
                 "<feTurbulence type='fractalNoise' baseFrequency='.55' numOctaves='3' seed='11'/>"
                 "<feColorMatrix values='0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 -3.4 0 0 0 2.75'/></filter>"
                 "<rect width='100%' height='100%' filter='url(#t)'/></svg>")


def _cinta(col: str, ancho: int = 36, alto: int = 12) -> str:
    """Cinta de guilloché (ondas entrelazadas, como en los billetes): fondo de seguridad del pie del documento."""
    trazos = []
    for fase in (0, .25, .5, .75):
        pts = " L".join(f"{ancho * j / 36:.2f} {alto / 2 + (alto / 2 - 1.2) * math.sin(2 * math.pi * (j / 36 + fase)):.2f}"
                        for j in range(37))
        trazos.append(f"<path d='M{pts}' fill='none' stroke='{col}' stroke-width='.6'/>")
    return _svg_uri(f"<svg xmlns='http://www.w3.org/2000/svg' width='{ancho}' height='{alto}'>{''.join(trazos)}</svg>")


def _ficha(tam: int) -> str:
    """Emblema de la cabecera: ficha con una «M», a trazo."""
    t = tema()
    return (f'<svg class="em-ficha" width="{tam}" height="{tam}" viewBox="0 0 46 46" aria-hidden="true">'
            f'<circle cx="23" cy="23" r="21.6" fill="none" stroke="{t.ORO}" stroke-width="1.2"/>'
            f'<circle cx="23" cy="23" r="17" fill="none" stroke="{t.ORO}" stroke-width="2.6" stroke-opacity=".55" '
            f'stroke-dasharray="3.2 3.476"/>'
            f'<circle cx="23" cy="23" r="12.6" fill="{t.FONDO}" stroke="{t.ORO}" stroke-width=".8"/>'
            f'<text x="23" y="28.4" text-anchor="middle" font-family="IBM Plex Sans, Segoe UI, sans-serif" '
            f'font-size="15" font-weight="600" fill="{t.ORO_CLARO}">M</text></svg>')


# =============================================================================
# Hoja de estilos de la aplicación
# =============================================================================
def css() -> str:
    """Hoja de estilos del tema activo. Tres niveles de separación: un filete de latón bajo la cabecera, espacio
    entre zonas y nada dentro de ellas. Sans para todo; mono sólo para números de figura y de expediente."""
    t = tema()
    sombra = "0 6px 22px rgba(0,0,0,.45)" if t.oscuro else "0 6px 20px rgba(60,50,30,.16)"
    return f"""<style>
@import url("https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500&family=IBM+Plex+Sans:wght@400;500;600&display=swap");
/* la barra de Streamlit (menú y aviso de «ejecutando») es transparente y no tapa los clics de la cabecera */
[data-testid="stHeader"] {{ background: transparent; pointer-events: none; }}
[data-testid="stHeader"] [data-testid="stMainMenu"], [data-testid="stHeader"] [data-testid="stStatusWidget"],
[data-testid="stHeader"] button, [data-testid="stHeader"] a {{ pointer-events: auto; }}
[data-testid="stApp"] {{ background: {t.FONDO} radial-gradient(ellipse 115% 90% at 50% 30%, {t.FONDO} 60%, {t.VINETA} 100%) fixed;
    font-variant-numeric: tabular-nums; }}
[data-testid="stApp"]::after {{ content: ""; position: fixed; inset: 0; pointer-events: none; z-index: 999;
    background-image: url("{t.GRANO}"); opacity: {t.OPACIDAD_GRANO}; }}
[data-testid="stMainBlockContainer"] {{ padding-top: 2.3rem; padding-bottom: 2rem; max-width: 1600px; }}
::selection {{ background: {t.SELECCION}; color: {t.SELECCION_TEXTO}; }}
/* Streamlit da margen negativo a los bloques de texto (pensado para párrafos): no a las piezas propias */
[data-testid="stMarkdownContainer"]:has(> div[class^="em-"]) {{ margin-bottom: 0 !important; }}
.katex, [data-testid="stMetricValue"], [data-testid="stMetricDelta"], code {{ font-variant-numeric: tabular-nums; }}
[data-testid="stMetricLabel"] p {{ font-size: 12px; color: {t.GRIS}; }}
[data-testid="stMetricValue"] {{ font-size: 21px; font-weight: 500; color: {t.MARFIL}; }}
[data-testid="stCaptionContainer"] {{ color: {t.GRIS}; }}
[data-testid="stWidgetLabel"] p {{ font-size: 12.5px; color: {t.GRIS}; }}
/* desplegables sin caja: una línea de texto que se abre */
[data-testid="stExpander"] details {{ border: 0; border-top: 1px solid {t.FILETE}; border-radius: 0; background: transparent; }}
[data-testid="stExpander"] summary {{ padding-left: 0; color: {t.GRIS}; }}
[data-testid="stExpander"] summary:hover {{ color: {t.MARFIL}; }}
[data-testid="stExpanderDetails"] {{ padding-left: 0; padding-right: 0; }}
.stTabs [data-baseweb="tab"] p {{ font-size: 13.5px; }}
.stTabs [data-baseweb="tab-panel"] {{ animation: em-aparece .25s ease-out both; }}

/* ---- cabecera: emblema, controles y archivo en una fila; debajo, el único filete de latón */
.st-key-cabecera {{ border-bottom: 1px solid {t.ORO}; padding-bottom: 12px; margin-bottom: 4px; }}
.em-cab {{ display: flex; align-items: center; gap: 12px; }}
.em-ficha {{ flex: none; }}
.em-marca {{ font: 600 21px/1.1 {SANS}; letter-spacing: .02em; color: {t.MARFIL}; white-space: nowrap; }}
.em-sub {{ font: 10.5px/1.3 {MONO}; letter-spacing: .1em; text-transform: uppercase; color: {t.GRIS}; margin-top: 5px; }}

.em-nota {{ font-size: 12.5px; color: {t.GRIS}; line-height: 1.5; }}
.em-nota b {{ color: {t.TEXTO}; font-weight: 500; }}
.em-alertas {{ font-size: 12.5px; line-height: 1.6; color: {t.ORO_CLARO}; margin-top: .2rem; }}
.em-alertas b {{ color: {t.MARFIL}; font-weight: 500; }}
.em-error {{ color: {t.ROJO_CLARO}; font-size: 12.5px; line-height: 1.5; }}
.em-cuenta {{ font-size: 12.5px; line-height: 1.55; color: {t.GRIS}; }}
.em-cuenta b {{ color: {t.MARFIL}; font-weight: 500; }}
.em-cuenta b.baja {{ color: {t.ROJO_CLARO}; }}
.em-pista {{ font-size: 12.5px; color: {t.GRIS}; }}

/* ---- orden de mérito (empresas) y disposición a pagar (grupos): una fila por tipo sobre una escala de precios */
.em-mer {{ display: grid; grid-template-columns: minmax(150px, 1.3fr) minmax(220px, 3fr) minmax(120px, .95fr)
    minmax(110px, .85fr); gap: 0 20px; align-items: center; padding: 0 12px; font-variant-numeric: tabular-nums; }}
.em-mer-cab {{ font-size: 11.5px; color: {t.GRIS}; padding-bottom: 4px; border-bottom: 1px solid {t.BORDE}; }}
.em-mer-cab .r, .em-mer-fila .val {{ text-align: right; }}
.em-mer-cab .esc {{ position: relative; height: 34px; }}
.em-mer-cab .esc span {{ position: absolute; bottom: 2px; transform: translateX(-50%); font: 400 11px/1 {MONO};
    color: {t.GRIS_FRIO}; white-space: nowrap; }}
.em-mer-cab .esc span.ini {{ transform: none; }}
.em-mer-cab .esc span.fin {{ transform: translateX(-100%); }}
.em-mer-cab .esc span.p {{ top: 0; bottom: auto; font: 500 11.5px/1 {SANS}; color: {t.ORO_CLARO}; white-space: nowrap; }}
.em-mer-fila {{ min-height: 60px; border-bottom: 1px solid {t.FILETE}; transition: background .15s; }}
.em-mer-fila .nom {{ display: flex; align-items: center; gap: 8px; font-weight: 600; font-size: 14px; color: {t.MARFIL}; }}
.em-mer-fila .nom i {{ width: 9px; height: 9px; border-radius: 50%; flex: none; }}
.em-mer-fila .sub {{ font-size: 11.5px; color: {t.GRIS}; margin: 3px 0 0 17px; }}
.em-mer-fila .sub.mal {{ color: {t.ROJO_CLARO}; }}
.em-mer-fila.apagada .nom {{ color: {t.GRIS}; }}
.em-mer-fila .esc {{ position: relative; height: 38px; border-left: 1px solid {t.BORDE}; }}
.em-mer .esc .lp {{ position: absolute; top: 0; bottom: 0; border-left: 1px dashed {t.ORO}; }}
.em-mer-fila .esc .seg {{ position: absolute; top: 50%; height: 2px; margin-top: -1px; }}
.em-mer-fila .esc .o, .em-mer-fila .esc .f {{ position: absolute; top: 50%; width: 10px; height: 10px; margin: -5px 0 0 -5px;
    border-radius: 50%; box-sizing: border-box; }}
.em-mer-fila .esc .o {{ border: 2px solid; background: {t.FONDO}; }}
.em-mer-fila .esc .et {{ position: absolute; top: 50%; transform: translateY(-50%); font: 400 11px/1 {MONO}; color: {t.GRIS};
    white-space: nowrap; }}
.em-mer-fila .cuota {{ font-size: 13px; color: {t.TEXTO}; white-space: nowrap; }}
.em-mer-fila .cuota .bar {{ display: inline-block; vertical-align: middle; width: 62px; height: 6px; margin-right: 9px;
    border-radius: 3px; background: {t.BORDE}; overflow: hidden; }}
.em-mer-fila .cuota .bar b {{ display: block; height: 100%; border-radius: 3px; }}
.em-mer-fila .cuota.no {{ color: {t.ROJO_CLARO}; }}
.em-mer-fila .val {{ font-size: 15px; font-weight: 600; color: {t.MARFIL}; white-space: nowrap; }}
.em-mer-fila .val.baja {{ color: {t.ROJO_CLARO}; }}
.em-mer-fila .val small, .em-mer-fila .cuota small {{ display: block; margin-top: 3px; font-size: 11.5px; font-weight: 400;
    color: {t.GRIS}; }}
.em-mer-fila .cuota small {{ margin-left: 71px; }}
.em-mer-fila.sel {{ background: {t.PANEL2}; box-shadow: inset 3px 0 0 {t.ORO}; }}
[class*="st-key-"][class*="_fila_"] {{ position: relative; gap: 0; }}
[class*="st-key-"][class*="_fila_"]:hover .em-mer-fila {{ background: {t.PANEL2}; }}
[class*="st-key-"][class*="_filabtn_"] {{ position: absolute; inset: 0; z-index: 3; margin: 0; width: 100% !important;
    max-width: none !important; }}
[class*="st-key-"][class*="_filabtn_"] div, [class*="st-key-"][class*="_filabtn_"] button {{ width: 100% !important;
    max-width: none !important; height: 100%; }}
[class*="st-key-"][class*="_filabtn_"] button {{ background: transparent; border: 0; border-radius: 0; cursor: pointer; }}
[class*="st-key-"][class*="_filabtn_"] button p {{ color: transparent; }}
[class*="st-key-"][class*="_filabtn_"] button:focus-visible {{ outline: 1px solid {t.ORO}; outline-offset: -1px; }}
.em-mer-ley {{ display: flex; flex-wrap: wrap; gap: 4px 18px; font-size: 12px; color: {t.GRIS}; padding: 10px 12px 2px; }}
.em-mer-ley .o, .em-mer-ley .f {{ display: inline-block; width: 9px; height: 9px; border-radius: 50%; margin-right: 6px;
    vertical-align: -1px; box-sizing: border-box; }}
.em-mer-ley .o {{ border: 2px solid {t.GRIS}; }}
.em-mer-ley .f {{ background: {t.GRIS}; }}
.em-mer-ley .lp {{ display: inline-block; height: 11px; border-left: 1px dashed {t.ORO}; margin: 0 7px 0 4px; vertical-align: -1px; }}
@media (max-width: 760px) {{
  .em-mer {{ grid-template-columns: 1fr auto; gap: 6px 14px; padding: 8px 6px; }}
  .em-mer .esc {{ grid-column: 1 / -1; grid-row: 2; }}
  .em-mer-cab > div:nth-child(3) {{ display: none; }}
  .em-mer-fila .cuota {{ display: none; }}
}}

/* ---- editor de empresas y grupos: un panel bajo la tabla; sólo «Aplicar cambios» toca el mercado */
[class*="st-key-"][class*="_editor_"] details {{ border: 1px solid {t.BORDE}; border-radius: 6px; background: {t.PANEL2}; }}
[class*="st-key-"][class*="_editor_"] summary {{ padding-left: 16px; color: {t.MARFIL}; font-weight: 600; }}
[class*="st-key-"][class*="_editor_"] [data-testid="stExpanderDetails"] {{ padding: 4px 20px 20px; }}
.em-ed-vacio {{ font-size: 13.5px; color: {t.GRIS}; max-width: 72ch; margin: 2px 0 6px; line-height: 1.55; }}
.em-ed-vacio b {{ color: {t.TEXTO}; font-weight: 600; }}
.em-ed-tit {{ display: flex; align-items: baseline; gap: 10px; }}
.em-ed-tit .pt {{ width: 10px; height: 10px; border-radius: 50%; flex: none; align-self: center; }}
.em-ed-tit .modo {{ font-size: 12.5px; color: {t.GRIS}; }}
.em-ed-tit .nom {{ font-size: 19px; font-weight: 600; color: {t.MARFIL}; }}
.em-ed-estado {{ font-size: 13px; line-height: 1.55; color: {t.GRIS}; margin: 14px 0 6px; padding-top: 12px;
    border-top: 1px solid {t.FILETE}; }}
.em-ed-estado b {{ color: {t.MARFIL}; font-weight: 600; }}
.em-ed-estado .mal {{ color: {t.ROJO_CLARO}; }}
[class*="st-key-"][class*="_aplicar_"] button {{ min-height: 3.3rem; border-radius: 6px; }}
[class*="st-key-"][class*="_aplicar_"] button p {{ font-size: 16px; font-weight: 600; letter-spacing: .01em; }}
[class*="st-key-"][class*="_aplicar_"] button[kind*="primary"], [class*="st-key-"][class*="_aplicar_"] button[data-testid*="Primary"] {{
    color: {t.FONDO}; }}
[class*="st-key-"][class*="_aplicar_"] button:disabled {{ background: {t.PANEL}; border-color: {t.BORDE}; }}
[class*="st-key-"][class*="_aplicar_"] button:disabled p {{ color: {t.GRIS}; }}

/* ---- medidas: una cadena de pastillas, del mercado libre a la última medida */
.em-eti {{ font-size: 12.5px; color: {t.GRIS}; padding-right: 2px; white-space: nowrap; }}
.em-flecha {{ color: {t.GRIS_OSCURO}; font-size: 13px; }}
[class*="st-key-cadena_"] button {{ min-height: 32px; padding: 2px 12px; }}
[class*="st-key-cadena_"] button p {{ font-size: 13px; }}
[class*="st-key-cadena_"] button code {{ background: transparent; color: {t.ORO_CLARO}; font: 500 11.5px {MONO};
    padding: 0 3px 0 0; }}
[class*="st-key-cadena_"] button[kind*="primary"], [class*="st-key-cadena_"] button[data-testid*="Primary"] {{
    color: {t.FONDO}; }}
[class*="st-key-cadena_"] button[kind*="primary"] p, [class*="st-key-cadena_"] button[kind*="primary"] code,
[class*="st-key-cadena_"] button[data-testid*="Primary"] p, [class*="st-key-cadena_"] button[data-testid*="Primary"] code {{
    color: {t.FONDO}; }}
[class*="st-key-cadena_"] button del {{ color: {t.GRIS_OSCURO}; }}
[class*="st-key-cadena_"] button[kind*="primary"] del, [class*="st-key-cadena_"] button[data-testid*="Primary"] del {{
    color: {t.FONDO}; opacity: .7; }}
.em-paso-res {{ font-size: 12.5px; color: {t.GRIS}; }}
.em-paso-res b {{ color: {t.MARFIL}; font-weight: 500; }}

/* ---- indicadores: una o dos cifras protagonistas y una banda compacta; una cifra que cambia se «descifra» */
.em-kpis {{ display: grid; grid-template-columns: minmax(0, 1.1fr) minmax(0, 1.1fr) minmax(0, 3.7fr); column-gap: 8px;
    margin-top: .5rem; }}
.em-kpi {{ min-width: 0; }}
.em-kpi .l {{ font-size: 12.5px; line-height: 1.35; color: {t.GRIS}; white-space: nowrap; overflow: hidden;
    text-overflow: ellipsis; }}
.em-kpi .v {{ font-weight: 500; color: {t.MARFIL}; font-variant-numeric: tabular-nums; white-space: nowrap;
    overflow: hidden; text-overflow: ellipsis; position: relative; }}
.em-kpi .d {{ font-size: 12px; line-height: 1.35; color: {t.GRIS}; font-variant-numeric: tabular-nums;
    white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
.em-kpi .d.sube {{ color: {t.VERDE_CLARO}; }}
.em-kpi .d.baja {{ color: {t.ROJO_CLARO}; }}
.em-kpi.cero .v {{ color: {t.GRIS_OSCURO}; }}
.em-kpi.alerta .v {{ color: {t.ROJO_CLARO}; }}
.em-kpi.hero {{ padding: 8px 18px 10px 0; }}
.em-kpi.hero .v {{ font-size: 34px; line-height: 1.15; letter-spacing: -.01em; margin: 4px 0 2px; }}
.em-kpi.hero .d {{ font-size: 12.5px; }}
.em-banda {{ display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); column-gap: 18px; row-gap: 4px;
    padding-left: 12px; }}
.em-banda .em-kpi {{ padding: 8px 0 4px; }}
/* si la cifra y su diferencia no caben en una línea, la diferencia baja: nunca se corta la cifra */
.em-banda .vd {{ display: flex; flex-wrap: wrap; align-items: baseline; column-gap: 10px; margin-top: 2px; }}
.em-banda .v {{ font-size: 17px; overflow: visible; }}
@media (max-width: 1100px) {{ .em-kpis {{ grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); }}
  .em-banda {{ grid-column: 1 / -1; padding-left: 0; }} }}
@media (max-width: 640px) {{ .em-kpis {{ grid-template-columns: minmax(0, 1fr); }}
  .em-kpi.hero .v {{ font-size: 28px; }}
  .em-banda {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }} }}
.v.cx-a::after, .v.cx-b::after {{ content: ""; position: absolute; inset: 0; background: {t.FONDO}; color: {t.ORO};
    font-family: {MONO}; font-size: .78em; letter-spacing: .06em; white-space: nowrap; overflow: hidden;
    pointer-events: none; display: flex; align-items: center; }}
.v.cx-a::after {{ animation: em-cifra-a .6s linear forwards; }}
.v.cx-b::after {{ animation: em-cifra-b .6s linear forwards; }}
@keyframes em-cifra-a {{ 0% {{ content: "#·7Ø4/9·2#"; left: 0; }} 20% {{ content: "0/#2·Ø71·9"; }}
    40% {{ content: "4·Ø9#·/07"; }} 60% {{ content: "·7#0/Ø4·"; }} 80% {{ content: "Ø0·7#·4"; }}
    99% {{ content: "·#"; opacity: 1; }} 100% {{ left: 100%; opacity: 0; content: ""; }} }}
@keyframes em-cifra-b {{ 0% {{ content: "9#·0/Ø·47#"; left: 0; }} 20% {{ content: "·Ø7#1/0·9"; }}
    40% {{ content: "#2·Ø/·70#"; }} 60% {{ content: "0·#Ø7/·1"; }} 80% {{ content: "·0Ø7#·2"; }}
    99% {{ content: "#·"; opacity: 1; }} 100% {{ left: 100%; opacity: 0; content: ""; }} }}

/* ---- figuras: un título y la gráfica; sin cajas ni filetes */
[class*="st-key-tarjeta"] {{ gap: .25rem; }}
.em-tit {{ display: flex; flex-wrap: wrap; align-items: baseline; gap: 4px 9px; font: 600 13.5px/1.4 {SANS};
    color: {t.MARFIL}; }}
.em-tit .n {{ font: 500 10.5px/1 {MONO}; letter-spacing: .08em; color: {t.GRIS_OSCURO}; }}
.em-tit .det {{ font-weight: 400; font-size: 12.5px; color: {t.GRIS}; }}
.em-info {{ position: relative; align-self: center; display: inline-flex; align-items: center; justify-content: center;
    width: 15px; height: 15px; border: 1px solid {t.BORDE2}; border-radius: 50%; font: 600 9.5px/1 {SANS};
    color: {t.GRIS}; cursor: help; outline: none; }}
.em-info:hover, .em-info:focus {{ color: {t.MARFIL}; border-color: {t.GRIS}; }}
.em-info:hover::after, .em-info:focus::after {{ content: attr(data-tip); position: absolute; left: -8px; top: calc(100% + 7px);
    z-index: 60; width: max-content; max-width: min(320px, 70vw); white-space: normal; padding: 8px 10px;
    background: {t.PANEL}; color: {t.TEXTO}; border: 1px solid {t.BORDE2}; box-shadow: {sombra};
    font: 400 12px/1.5 {SANS}; letter-spacing: 0; text-transform: none; }}
.em-def {{ position: relative; cursor: help; outline: none; border-bottom: 1px dotted {t.GRIS_OSCURO}; }}
.em-def:hover, .em-def:focus {{ border-bottom-color: {t.ORO}; }}
.em-def:hover::after, .em-def:focus::after {{ content: attr(data-tip); position: absolute; left: 0; top: calc(100% + 7px);
    z-index: 60; width: max-content; max-width: min(300px, 70vw); white-space: normal; padding: 8px 10px;
    background: {t.PANEL}; color: {t.TEXTO}; border: 1px solid {t.BORDE2}; box-shadow: {sombra};
    font: 400 12px/1.5 {SANS}; letter-spacing: 0; text-transform: none; }}
.em-ley {{ display: flex; flex-wrap: wrap; align-items: center; gap: 3px 14px; font-size: 12px; color: {t.GRIS}; }}
.em-ley span {{ white-space: nowrap; }}
.em-ley i {{ display: inline-block; width: 14px; height: 2px; margin-right: 5px; vertical-align: middle; }}
.em-ley i.linea {{ height: 3px; }}
.em-ley i.area {{ width: 10px; height: 10px; }}
.em-ley i.punto {{ width: 8px; height: 8px; border-radius: 50%; }}
.em-vacio {{ display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 10px;
    text-align: center; padding: 0 12%; font-size: 13px; line-height: 1.5; color: {t.GRIS}; }}
.em-vacio svg {{ opacity: .55; }}
.em-vacio b {{ color: {t.TEXTO}; font-weight: 500; }}

.em-cmp {{ width: 100%; border-collapse: collapse; font-size: 13px; font-variant-numeric: tabular-nums; }}
.em-cmp th {{ font-size: 12px; font-weight: 500; color: {t.GRIS}; text-align: right; padding: 6px 10px;
    border-bottom: 1px solid {t.BORDE}; }}
.em-cmp th:first-child, .em-cmp td:first-child {{ text-align: left; padding-left: 0; }}
.em-cmp td {{ text-align: right; padding: 6px 10px; border-bottom: 1px solid {t.FILETE}; }}
.em-cmp td.sube {{ color: {t.VERDE_CLARO}; }}
.em-cmp td.baja {{ color: {t.ROJO_CLARO}; }}

/* ---- expedientes: uno por tipo de empresa */
[class*="st-key-expediente_"] {{ position: relative; border-top: 1px solid {t.FILETE}; padding-top: 12px; margin-top: 18px;
    gap: .45rem; animation: em-entra .4s ease-out both; }}
[class*="st-key-expediente_"] .katex {{ font-size: 1.02em; }}
.em-exp-cab {{ position: relative; min-height: 44px; padding-right: 190px; }}
.em-exp-ref {{ font: 500 10.5px/1.4 {MONO}; letter-spacing: .1em; text-transform: uppercase; color: {t.GRIS_OSCURO}; }}
.em-exp-tit {{ font: 600 19px/1.25 {SANS}; color: {t.MARFIL}; display: flex; align-items: center; gap: 9px;
    margin-top: 2px; }}
.em-exp-tit i {{ width: 9px; height: 9px; border-radius: 50%; flex: none; }}
.em-exp-sub {{ font-size: 12.5px; color: {t.GRIS}; margin-top: 3px; }}
.em-exp-sub b {{ color: {t.TEXTO}; font-weight: 500; }}
.em-estampa {{ position: absolute; top: 1px; right: 0; padding: 3px 9px 2px; border: 1px solid currentColor;
    font: 500 10.5px/1.35 {MONO}; letter-spacing: .1em; text-transform: uppercase; white-space: nowrap;
    animation: em-aparece .4s ease-out both; }}
.em-estampa.verde {{ color: {t.VERDE_CLARO}; }}
.em-estampa.ambar {{ color: {t.ORO_CLARO}; }}
.em-estampa.rojo {{ color: {t.ROJO_CLARO}; }}
.em-estampa.gris {{ color: {t.GRIS}; }}
.em-exp-met {{ display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); column-gap: 14px; margin: 4px 0 6px; }}
.em-exp-met > div {{ min-width: 0; }}
.em-exp-met .l {{ font-size: 12px; color: {t.GRIS}; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
.em-exp-met .v {{ font-size: 18px; font-weight: 500; color: {t.MARFIL}; font-variant-numeric: tabular-nums;
    position: relative; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
.em-exp-met .v.baja {{ color: {t.ROJO_CLARO}; }}
@media (max-width: 640px) {{ .em-exp-cab {{ padding-right: 0; }}
  .em-estampa {{ position: static; display: inline-block; margin-top: 6px; }}
  .em-exp-met {{ grid-template-columns: repeat(2, minmax(0, 1fr)); row-gap: 6px; }} }}

/* ---- pie de documento */
.em-pie {{ margin-top: 2.6rem; border-top: 1px solid {t.BORDE}; padding-top: 5px; }}
.em-pie .em-cinta {{ height: 12px; background: url("{_cinta(t.ORO)}") repeat-x; opacity: .2;
    -webkit-mask-image: linear-gradient(90deg, transparent, #000 12%, #000 88%, transparent);
    mask-image: linear-gradient(90deg, transparent, #000 12%, #000 88%, transparent); }}
.em-pie-t {{ display: flex; justify-content: space-between; gap: 1rem; flex-wrap: wrap; margin-top: 5px;
    font: 11px {MONO}; letter-spacing: .1em; text-transform: uppercase; color: {t.GRIS_OSCURO}; }}

/* ---- animaciones (algunas las usa también la pantalla de entrada) */
@keyframes em-gira {{ to {{ rotate: 360deg; }} }}
@keyframes em-brillo {{ from {{ background-position: 100% 0, 0 0; }} to {{ background-position: 0% 0, 0 0; }} }}
@keyframes em-golpe {{ 0% {{ opacity: 0; scale: 2.6; filter: blur(2px); }} 55% {{ opacity: 1; scale: .94; filter: blur(0); }}
    78% {{ scale: 1.03; }} 100% {{ scale: 1; }} }}
@keyframes em-entra {{ from {{ opacity: 0; translate: -8px 0; }} }}
@keyframes em-aparece {{ from {{ opacity: 0; }} }}
@media (prefers-reduced-motion: reduce) {{
  *, *::before, *::after {{ animation-duration: 0s !important; animation-delay: 0s !important;
                           animation-iteration-count: 1 !important; transition: none !important; }} }}
</style>"""


# =============================================================================
# Pantalla de entrada (igual en los dos temas)
# =============================================================================
# La portada conserva su propia puesta en escena: oro brillante, serif y máquina de escribir.
P_ORO, P_ORO_CLARO, P_GRIS, P_GRIS_OSCURO = "#C9A54C", "#E2C77A", "#9A968C", "#8A867D"
P_ROJO, P_VERDE = "#E5484D", "#6FD3A8"
P_SERIF = '"Cormorant Garamond", Georgia, serif'
P_MONO = '"Special Elite", "Courier New", monospace'


def roseta(tam: int = 600) -> str:
    """Roseta de guilloché: anillos de ondas entrelazadas que se dibujan solos (pantalla de entrada)."""
    c = tam / 2
    bandas = ((118, 16, 14, 9, 14), (200, 26, 24, 12, 14), (268, 10, 60, 5, 10))  # radio, amplitud, ondas, copias, pts
    defs, usos, retraso = [], [], 0.0
    for b, (R0, a, n, copias, ppo) in enumerate(bandas):
        pts = []
        for j in range(n * ppo):
            t = 2 * math.pi * j / (n * ppo)
            r = R0 + a * math.sin(n * t)
            pts.append(f"{c + r * math.cos(t):.1f} {c + r * math.sin(t):.1f}")
        defs.append(f'<path id="em-b{b}" pathLength="1" d="M{" L".join(pts)}Z"/>')
        for i in range(copias):
            usos.append(f'<use href="#em-b{b}" transform="rotate({360 / n / copias * i:.3f} {c} {c})" '
                        f'style="animation-delay:{retraso:.2f}s"/>')
            retraso += 0.06
    return (f'<svg class="em-p-roseta" viewBox="0 0 {tam} {tam}" aria-hidden="true"><defs>{"".join(defs)}</defs>'
            f'<g fill="none" stroke="{P_ORO}" stroke-width=".7">{"".join(usos)}</g></svg>')


CSS_PORTADA = f"""<style>
@import url("https://fonts.googleapis.com/css2?family=Cormorant+Garamond:wght@600&family=Special+Elite&family=Inter:wght@600;800&display=swap");
[data-testid="stHeader"], [data-testid="stToolbar"], [data-testid="stDecoration"] {{ display: none !important; }}
@property --em-pct {{ syntax: "<integer>"; inherits: true; initial-value: 0; }}
.em-portada {{ position: fixed; inset: 0; z-index: 990; display: flex; align-items: center; justify-content: center;
    background: radial-gradient(ellipse at 50% 45%, #1C1B18 0%, #0F0E0C 55%, #070706 100%); overflow: hidden; }}
.em-p-roseta {{ position: absolute; left: 50%; top: 50%; width: min(1000px, 135vmin); height: auto; translate: -50% -50%;
    opacity: .26; animation: em-gira 180s linear infinite; will-change: rotate; }}
.em-p-roseta use {{ stroke-dasharray: 1; stroke-dashoffset: 1; animation: em-trazo 2.4s cubic-bezier(.6,0,.3,1) forwards; }}
.em-p-marco {{ position: relative; width: min(780px, 92vw); height: 560px; display: flex; flex-direction: column;
    align-items: center; padding-top: 50px; background: rgba(17,16,14,.66);
    animation: em-sacude .32s 4.18s both; }}
.em-p-linea {{ position: absolute; background: rgba(201,165,76,.6); }}
.em-p-linea.l1 {{ top: 0; left: 0; right: 0; height: 1px; transform-origin: left; animation: em-linea-x .5s .15s ease-out both; }}
.em-p-linea.l2 {{ top: 0; right: 0; bottom: 0; width: 1px; transform-origin: top; animation: em-linea-y .45s .6s ease-out both; }}
.em-p-linea.l3 {{ bottom: 0; left: 0; right: 0; height: 1px; transform-origin: right; animation: em-linea-x .5s 1s ease-out both; }}
.em-p-linea.l4 {{ top: 0; left: 0; bottom: 0; width: 1px; transform-origin: bottom; animation: em-linea-y .45s 1.45s ease-out both; }}
.em-p-esq {{ position: absolute; width: 24px; height: 24px; border: 0 solid {P_ORO_CLARO}; animation: em-aparece .5s 1.7s both; }}
.em-p-esq.si {{ top: -8px; left: -8px; border-top-width: 2px; border-left-width: 2px; }}
.em-p-esq.sd {{ top: -8px; right: -8px; border-top-width: 2px; border-right-width: 2px; }}
.em-p-esq.ii {{ bottom: -8px; left: -8px; border-bottom-width: 2px; border-left-width: 2px; }}
.em-p-esq.id {{ bottom: -8px; right: -8px; border-bottom-width: 2px; border-right-width: 2px; }}
.em-p-recorte {{ position: absolute; inset: 0; overflow: hidden; pointer-events: none; }}
.em-p-scan {{ position: absolute; left: 0; right: 0; height: 80px; top: -80px;
    background: linear-gradient(180deg, transparent, rgba(226,199,122,.08) 80%, rgba(226,199,122,.55) 100%);
    animation: em-scan 1.7s .45s ease-in-out both; }}
.em-p-meta {{ position: absolute; top: 17px; left: 24px; right: 24px; display: flex; justify-content: space-between;
    font: min(13px, 2.8vw) {P_MONO}; letter-spacing: .12em; color: {P_GRIS}; text-transform: uppercase; }}
.em-p-meta span {{ display: inline-block; white-space: nowrap; animation: em-teclea 1.1s .9s steps(28) both; }}
.em-p-meta span.t2 {{ animation: em-teclea .6s 1.9s steps(10) both; color: {P_ORO}; }}
/* emblema (emblema.py): una mecha dorada recorre las letras, que se rellenan y se desplazan; otra dibuja el escudo,
   que se ilumina y recibe un destello */
.em-p-emblema {{ margin-top: 8px; max-width: 92%; height: auto; overflow: visible; filter: drop-shadow(0 0 18px rgba(201,165,76,.22)); }}
.em-7-mov {{ animation: em-7-desliza .7s 2.05s cubic-bezier(.65,0,.35,1) both; }}
.em-7-trazo {{ fill: none; stroke: {P_ORO_CLARO}; stroke-width: 1.3; stroke-linejoin: round; stroke-dasharray: 1 1;
    stroke-dashoffset: 1; animation: em-trazo 1.25s cubic-bezier(.45,.05,.55,.95) both; }}
.em-7-chispa {{ fill: none; stroke: #FFF4CC; stroke-width: 3.6; stroke-linecap: round; stroke-dasharray: .004 2;
    opacity: 0; filter: drop-shadow(0 0 3px #FFD978) drop-shadow(0 0 9px rgba(255,160,50,.95));
    animation: em-chispa 1.25s cubic-bezier(.45,.05,.55,.95) both; }}
.em-7-relleno {{ fill: url(#em-oro-g); fill-opacity: 0; animation: em-rellena .6s ease-out both; }}
.em-e-trazo {{ fill: none; stroke: {P_ORO_CLARO}; stroke-width: 1.1; stroke-linejoin: round; stroke-dasharray: 1 1;
    stroke-dashoffset: 1; animation: em-trazo 1.2s 2.2s cubic-bezier(.45,.05,.55,.95) both, em-e-apaga .8s 3.3s ease both; }}
.em-e-img {{ animation: em-e-aparece .8s 3.15s ease-out both; }}
.em-e-brillo {{ fill: url(#em-brillo-g); animation: em-e-barre .9s 3.9s ease-in-out both; }}
@keyframes em-chispa {{ 0% {{ stroke-dashoffset: 0; opacity: 0; }} 3% {{ opacity: 1; }} 95% {{ opacity: 1; }}
    100% {{ stroke-dashoffset: -1; opacity: 0; }} }}
@keyframes em-rellena {{ to {{ fill-opacity: 1; }} }}
@keyframes em-7-desliza {{ from {{ transform: translateX({_em.DESPLAZA}px); }} }}
@keyframes em-e-apaga {{ to {{ stroke-opacity: .2; }} }}
@keyframes em-e-aparece {{ from {{ opacity: 0; filter: blur(4px) brightness(1.9); }} to {{ opacity: 1; filter: none; }} }}
@keyframes em-e-barre {{ from {{ transform: translateX(0) skewX(-18deg); }} to {{ transform: translateX({_em.ESCUDO[2] + 110:.0f}px) skewX(-18deg); }} }}
.em-p-titulo {{ font-family: {P_SERIF}; font-size: min(76px, 13.4vw); white-space: nowrap; font-weight: 600; letter-spacing: .05em; line-height: 1.05;
    margin-top: 16px; padding: 0 .1em;
    background: linear-gradient(100deg, transparent 40%, rgba(255,246,214,.95) 50%, transparent 60%) 100% 0 / 300% 100% no-repeat,
                linear-gradient(180deg, #F2DC96 0%, {P_ORO} 58%, #94712C 100%);
    -webkit-background-clip: text; background-clip: text; color: transparent;
    animation: em-foco 1.2s 1.3s cubic-bezier(.55,.085,.68,.53) both, em-brillo 2.4s 2.9s ease-in-out both; }}
.em-p-sub {{ font-size: min(12.5px, 2.5vw); letter-spacing: .42em; text-transform: uppercase; color: {P_GRIS}; margin-top: 12px; white-space: nowrap;
    padding-left: .42em; animation: em-separa 1.1s 1.8s cubic-bezier(.215,.61,.355,1) both; }}
.em-p-carga {{ width: 380px; max-width: 80%; margin-top: 30px; font: 12.5px {P_MONO}; color: {P_GRIS};
    letter-spacing: .16em; text-transform: uppercase; animation: em-aparece .4s 2.1s both; }}
.em-p-carga-t {{ display: flex; justify-content: space-between; }}
.em-p-pct {{ --em-pct: 100; animation: em-pct 1.3s 2.2s cubic-bezier(.4,0,.2,1) both; color: {P_ORO_CLARO}; }}
.em-p-pct::after {{ counter-reset: pct var(--em-pct); content: counter(pct) " %"; }}
.em-p-barra {{ height: 3px; background: #23262B; margin-top: 8px; overflow: hidden; border-radius: 2px; }}
.em-p-barra i {{ display: block; height: 100%; width: 100%; background: linear-gradient(90deg, {P_ORO}, {P_ORO_CLARO});
    box-shadow: 0 0 12px {P_ORO}; animation: em-barra 1.3s 2.2s cubic-bezier(.4,0,.2,1) both; }}
.em-p-ok {{ margin-top: 10px; color: {P_VERDE}; letter-spacing: .3em; animation: em-parpadea .7s 3.5s both; }}
.em-p-sello {{ position: absolute; right: 3%; bottom: 9%; rotate: -11deg; color: {P_ROJO}; border: 3px solid currentColor;
    outline: 1.5px solid currentColor; outline-offset: 3px; border-radius: 4px; padding: 7px 18px 6px;
    font: 800 30px/1 Inter, sans-serif; letter-spacing: .14em; text-transform: uppercase; text-align: center;
    -webkit-mask-image: url("{TINTA}"); mask-image: url("{TINTA}");
    animation: em-golpe .45s 3.95s cubic-bezier(.2,1.6,.35,1) both; }}
.em-p-sello small {{ display: block; font-size: 9.5px; font-weight: 700; letter-spacing: .34em; margin-top: 6px; }}
.em-p-pie {{ position: absolute; bottom: 24px; left: 0; right: 0; text-align: center; font: 12px {P_MONO};
    letter-spacing: .2em; text-transform: uppercase; color: {P_GRIS_OSCURO}; animation: em-aparece .8s 4.6s both; }}
@media (max-width: 640px) {{ .em-p-sello {{ font-size: 19px; right: 4%; bottom: 3%; padding: 5px 11px 4px; }}
    .em-p-sello small {{ font-size: 7px; }} .st-key-entrar {{ top: calc(50% + 165px) !important; }} }}
/* el botón es un botón de Streamlit, colocado sobre la portada */
.st-key-entrar {{ position: fixed; left: 50%; top: calc(50% + 200px); translate: -50% -50%; z-index: 995; width: auto !important;
    animation: em-pop .7s 4.2s cubic-bezier(.2,1.5,.35,1) both; }}
.st-key-entrar button {{ position: relative; width: 110px; height: 110px; border-radius: 50%; padding: 0;
    background: radial-gradient(circle at 50% 38%, #202227 0%, #0B0C0E 72%); border: 1.5px solid {P_ORO}; color: {P_ORO_CLARO};
    box-shadow: 0 0 0 10px rgba(201,165,76,.05), 0 0 40px rgba(201,165,76,.22); transition: box-shadow .3s, color .3s; }}
.st-key-entrar button::before {{ content: ""; position: absolute; inset: -10px; border-radius: 50%;
    border: 3px dashed rgba(201,165,76,.85); animation: em-gira 16s linear infinite; }}
.st-key-entrar button::after {{ content: ""; position: absolute; inset: -10px; border-radius: 50%;
    border: 1px solid rgba(226,199,122,.6); animation: em-halo 2.4s 4.9s ease-out infinite; }}
.st-key-entrar button p {{ font-size: 12.5px; letter-spacing: .3em; text-transform: uppercase; font-weight: 600;
    margin-left: .3em; }}
.st-key-entrar button:hover {{ color: #fff; border-color: {P_ORO_CLARO};
    box-shadow: 0 0 0 10px rgba(201,165,76,.12), 0 0 60px rgba(201,165,76,.45); }}
.st-key-entrar button:hover::before {{ animation-duration: 3s; }}
@keyframes em-trazo {{ to {{ stroke-dashoffset: 0; }} }}
@keyframes em-linea-x {{ from {{ transform: scaleX(0); }} }}
@keyframes em-linea-y {{ from {{ transform: scaleY(0); }} }}
@keyframes em-scan {{ 0% {{ top: -80px; opacity: 0; }} 12% {{ opacity: 1; }} 88% {{ opacity: 1; }} 100% {{ top: 100%; opacity: 0; }} }}
@keyframes em-teclea {{ from {{ clip-path: inset(0 100% 0 0); }} to {{ clip-path: inset(0 0 0 0); }} }}
@keyframes em-foco {{ from {{ filter: blur(14px); opacity: 0; }} }}
@keyframes em-separa {{ from {{ letter-spacing: -.5em; opacity: 0; }} 40% {{ opacity: .6; }} }}
@keyframes em-pct {{ from {{ --em-pct: 0; }} to {{ --em-pct: 100; }} }}
@keyframes em-barra {{ from {{ width: 0; }} to {{ width: 100%; }} }}
@keyframes em-parpadea {{ 0% {{ opacity: 0; }} 20% {{ opacity: 1; }} 32% {{ opacity: .15; }} 46% {{ opacity: 1; }}
    60% {{ opacity: .3; }} 100% {{ opacity: 1; }} }}
@keyframes em-sacude {{ 0%, 100% {{ translate: 0 0; }} 20% {{ translate: -3px 2px; }} 40% {{ translate: 3px -1px; }}
    60% {{ translate: -2px 1px; }} 80% {{ translate: 1px 0; }} }}
@keyframes em-pop {{ from {{ scale: 0; opacity: 0; }} 60% {{ opacity: 1; }} }}
@keyframes em-halo {{ from {{ inset: -10px; opacity: .9; }} to {{ inset: -34px; opacity: 0; }} }}
</style>"""


def portada() -> str:
    """Pantalla de entrada: hoja de estilos y HTML, sin líneas en blanco (para que el Markdown no lo corte)."""
    lineas = "".join(f'<span class="em-p-linea l{i}"></span>' for i in range(1, 5))
    esquinas = "".join(f'<span class="em-p-esq {p}"></span>' for p in ("si", "sd", "ii", "id"))
    # cada <style> y el HTML empiezan en su propia línea: el Markdown corta los bloques HTML por líneas
    return (CSS_PORTADA + '\n<div class="em-portada">' + roseta() + '<div class="em-p-marco">' + lineas + esquinas
            + '<div class="em-p-recorte"><div class="em-p-scan"></div></div>'
            + '<div class="em-p-meta"><span class="t1">Sección M · Archivo central</span>'
              f'<span class="t2">{_em.REF}</span></div>'
            + emblema()
            + '<div class="em-p-titulo">Expediente M</div>'
            + '<div class="em-p-sub">Simulador de mercado competitivo</div>'
            + '<div class="em-p-carga"><div class="em-p-carga-t"><span>Descifrando expediente</span>'
              '<span class="em-p-pct"></span></div><div class="em-p-barra"><i></i></div>'
              '<div class="em-p-ok">● Acceso concedido</div></div>'
            + '<div class="em-p-sello">Top secret<small>Alto secreto · copia única</small></div>'
            + '</div><div class="em-p-pie">Pulsa «Entrar» o la tecla Intro</div></div>')


def emblema() -> str:
    """Letras y escudo de la portada (ver emblema.py). El escudo va detrás en el SVG: las letras, que empiezan
    centradas, se desplazan a la izquierda (DESPLAZA) y descubren el sitio donde la mecha dibuja el escudo."""
    x, y, w, h = _em.ESCUDO
    digitos = "".join(
        f'<path class="em-7-relleno" d="{d}" fill-rule="evenodd" style="animation-delay:{1.6 + .1 * i:.2f}s"/>'
        f'<path class="em-7-trazo" pathLength="1" d="{d}" style="animation-delay:{.3 + .18 * i:.2f}s"/>'
        f'<path class="em-7-chispa" pathLength="1" d="{d}" style="animation-delay:{.3 + .18 * i:.2f}s"/>'
        for i, d in enumerate(_em.DIGITOS))
    contorno = "".join(
        f'<path class="em-e-trazo" pathLength="1" d="{d}"/>'
        f'<path class="em-7-chispa" pathLength="1" d="{d}" style="animation-delay:2.2s;animation-duration:1.2s"/>'
        for d in _em.CONTORNO_ESCUDO)
    return (f'<svg class="em-p-emblema" width="{_em.ANCHO:.0f}" height="{_em.ALTO:.0f}" '
            f'viewBox="0 0 {_em.ANCHO} {_em.ALTO}" aria-hidden="true"><defs>'
            '<linearGradient id="em-oro-g" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#F2DC96"/>'
            f'<stop offset=".58" stop-color="{P_ORO}"/><stop offset="1" stop-color="#94712C"/></linearGradient>'
            '<linearGradient id="em-brillo-g" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#FFF6D6" '
            'stop-opacity="0"/><stop offset=".5" stop-color="#FFF6D6" stop-opacity=".85"/><stop offset="1" '
            'stop-color="#FFF6D6" stop-opacity="0"/></linearGradient>'
            f'<image id="em-escudo-img" href="{_em.imagen_escudo()}" x="{x}" y="{y}" width="{w}" height="{h}"/>'
            '<mask id="em-escudo-mascara" style="mask-type:alpha"><use href="#em-escudo-img"/></mask></defs>'
            f'<g class="em-e">{contorno}<use class="em-e-img" href="#em-escudo-img"/>'
            f'<g mask="url(#em-escudo-mascara)"><rect class="em-e-brillo" x="{x - 55:.1f}" y="{y}" width="44" '
            f'height="{h}"/></g></g><g class="em-7-mov">{digitos}</g></svg>')


# La tecla Intro pulsa «Entrar» (único JavaScript de la aplicación)
JS_ENTRAR = """<script>
(() => {
  if (window.__emEntrar) return;
  window.__emEntrar = true;
  document.addEventListener("keydown", (ev) => {
    if (ev.key !== "Enter" || ev.repeat) return;
    const b = document.querySelector(".st-key-entrar button");
    if (b) { ev.preventDefault(); b.click(); }
  });
})();
</script>"""

# Al entrar, la aplicación aparece tras un diafragma que se abre desde el centro
IRIS = """<style>
@property --em-iris { syntax: "<length>"; inherits: false; initial-value: 0px; }
.em-iris { position: fixed; inset: 0; z-index: 998; pointer-events: none;
  background: radial-gradient(circle at 50% 50%, transparent 0 var(--em-iris), rgba(226,199,122,.9) calc(var(--em-iris) + 1px),
              #050506 calc(var(--em-iris) + 3px));
  animation: em-iris 1.3s .25s cubic-bezier(.7,0,.3,1) both; }
@keyframes em-iris { from { --em-iris: 0px; } 90% { opacity: 1; } to { --em-iris: 120vmax; opacity: 0; visibility: hidden; } }
</style><div class="em-iris"></div>"""


# =============================================================================
# Piezas HTML
# =============================================================================
def cabecera() -> str:
    return (f'<div class="em-cab">{_ficha(36)}<div><div class="em-marca">Expediente M</div>'
            f'<div class="em-sub">Simulador de mercado competitivo</div></div></div>')


def _kpi(c: dict, banda: bool) -> str:
    clase = ("em-kpi" + ("" if banda else " hero") + (" alerta" if c.get("alerta") else "")
             + (" cero" if c.get("cero") else ""))
    ayuda = f' title="{escape(c["ayuda"])}"' if c.get("ayuda") else ""
    anim = f' {c["anim"]}' if c.get("anim") else ""
    v = f'<div class="v{anim}">{escape(c["v"])}</div>'
    d = f'<div class="d {c.get("c", "")}">{escape(c.get("d", "")) or "&nbsp;"}</div>'
    return (f'<div class="{clase}"{ayuda}><div class="l">{escape(c["l"])}</div>'
            + (f'<div class="vd">{v}{d}</div>' if banda else v + d) + "</div>")


def kpis(celdas: list[dict]) -> str:
    """Las celdas con "hero" van grandes a la izquierda; el resto, en una banda compacta de tres columnas.
    celdas: {"l": etiqueta, "v": valor, "d": diferencia ("" si no cambia), "c": "sube"|"baja"|"", "alerta": bool,
    "cero": bool (cifra a cero que no cambia: se apaga), "ayuda", "hero", "anim": "cx-a"|"cx-b" si acaba de cambiar}."""
    heroes = "".join(_kpi(c, False) for c in celdas if c.get("hero"))
    banda = "".join(_kpi(c, True) for c in celdas if not c.get("hero"))
    return f'<div class="em-kpis">{heroes}<div class="em-banda">{banda}</div></div>'


def leyenda(items: list[tuple[str, str, str]]) -> str:
    """items: (color, texto, tipo) con tipo 'linea', 'discontinua', 'area' o 'punto'."""
    partes = []
    for col, texto, tipo in items:
        if tipo == "discontinua":
            marca = f'<i style="background: repeating-linear-gradient(90deg, {col} 0 4px, transparent 4px 7px)"></i>'
        else:
            marca = f'<i class="{tipo}" style="background:{col}"></i>'
        partes.append(f"<span>{marca}{escape(texto)}</span>")
    return f'<div class="em-ley">{"".join(partes)}</div>'


def info(texto: str) -> str:
    """Icono «i» con la explicación al pasar el ratón (o al enfocarlo con el teclado)."""
    return f'<span class="em-info" tabindex="0" role="note" aria-label="{escape(texto)}" data-tip="{escape(texto)}">i</span>'


def definicion(texto: str, tip: str) -> str:
    """Término con su definición al pasar el ratón (o al enfocarlo con el teclado)."""
    return (f'<span class="em-def" tabindex="0" role="note" aria-label="{escape(texto)}: {escape(tip)}" '
            f'data-tip="{escape(tip)}">{escape(texto)}</span>')


def titulo(texto: str, num: int | None = None, detalle: str = "", ayuda: str = "", define: str = "") -> str:
    """Título de figura o de ficha: número (técnico), nombre (con su definición al pasar el ratón, si la hay), un
    dato al lado y la explicación en un «i»."""
    n = f'<span class="n">Fig. {num:02d}</span>' if num else ""
    det = f'<span class="det">{escape(detalle)}</span>' if detalle else ""
    nombre = definicion(texto, define) if define else escape(texto)
    return f'<div class="em-tit">{n}{nombre}{det}{info(ayuda) if ayuda else ""}</div>'


def escala_precios(maximo: float) -> tuple[float, list[float]]:
    """Fin y marcas de una escala de 0 a algo más que «maximo», en pasos redondos (1, 2, 2,5 o 5 por potencia de 10)."""
    maximo = max(maximo, 1e-9)
    bruto = maximo / 4
    pot = 10 ** math.floor(math.log10(bruto))
    paso = next(m * pot for m in (1, 2, 2.5, 5, 10) if bruto <= m * pot * 1.0000001)
    fin = math.ceil(maximo / paso - 1e-9) * paso
    return fin, [i * paso for i in range(int(round(fin / paso)) + 1)]


def _pc(v: float, fin: float) -> float:
    return max(0.0, min(100.0, 100.0 * v / fin))


def merito_cabecera(cols: tuple[str, str, str], fin: float, marcas: list[tuple[float, str]], p: float,
                    etiqueta_p: str) -> str:
    """Cabecera: nombre de las columnas y, sobre la escala, sus marcas y el precio."""
    n = len(marcas)
    esc = "".join(f'<span class="{"ini" if i == 0 else "fin" if i == n - 1 else ""}" style="left:{_pc(v, fin):.2f}%">'
                  f'{escape(txt)}</span>' for i, (v, txt) in enumerate(marcas))
    pp = _pc(p, fin)
    lado = "translateX(-100%)" if pp > 80 else "translateX(-50%)" if pp > 12 else "none"
    esc += f'<span class="p" style="left:{pp:.2f}%;transform:{lado}">{escape(etiqueta_p)}</span>'
    return (f'<div class="em-mer em-mer-cab"><div>{escape(cols[0])}</div><div class="esc">{esc}</div>'
            f'<div>{escape(cols[1])}</div><div class="r">{escape(cols[2])}</div></div>')


def escalon(col: str, fin: float, p: float, hasta: float | None, desde: float | None = None, etiqueta: str = "") -> str:
    """Lo de una fila sobre la escala: el precio (línea), un tramo de «desde» (círculo hueco) a «hasta» (círculo
    lleno) y su cifra al lado. hasta = inf: más allá de la escala."""
    h = '<div class="lp" style="left:%.2f%%"></div>' % _pc(p, fin)
    if hasta is None:
        return h
    b = 100.0 if not math.isfinite(hasta) else _pc(hasta, fin)
    a = _pc(desde, fin) if desde is not None else None
    if a is not None and b - a > 0.05:
        h += f'<div class="seg" style="left:{a:.2f}%;width:{b - a:.2f}%;background:{col}"></div>'
    if a is not None:
        h += f'<div class="o" style="left:{a:.2f}%;border-color:{col}"></div>'
    h += f'<div class="f" style="left:{b:.2f}%;background:{col}"></div>'
    if etiqueta:
        izq = min(a if a is not None else b, b)
        if b > 72:  # cerca del final: la cifra va a la izquierda del tramo
            h += f'<div class="et" style="right:calc({100 - izq:.2f}% + 10px)">{escape(etiqueta)}</div>'
        else:
            h += f'<div class="et" style="left:calc({b:.2f}% + 10px)">{escape(etiqueta)}</div>'
    return h


def merito_fila(col: str, nombre: str, sub: str, esc_html: str, cuota: float | None, cuota_txt: str, cuota_sub: str,
                valor_txt: str, valor_sub: str, baja: bool = False, sel: bool = False, apagada: bool = False,
                sub_mal: bool = False) -> str:
    """Una fila: color y nombre (con su descripción), escala, cuota (barra y porcentaje) y valor."""
    clases = "em-mer em-mer-fila" + (" sel" if sel else "") + (" apagada" if apagada else "")
    if cuota is None:
        c = f'<div class="cuota no">{escape(cuota_txt)}</div>' if cuota_txt else "<div></div>"
    else:
        c = (f'<div class="cuota"><span class="bar"><b style="width:{max(0.0, min(100.0, cuota)):.1f}%;'
             f'background:{col}"></b></span>{escape(cuota_txt)}'
             + (f"<small>{escape(cuota_sub)}</small>" if cuota_sub else "") + "</div>")
    v = (f'<div class="val{" baja" if baja else ""}">{escape(valor_txt)}'
         + (f"<small>{escape(valor_sub)}</small>" if valor_sub else "") + "</div>")
    return (f'<div class="{clases}"><div><div class="nom"><i style="background:{col}"></i>{escape(nombre)}</div>'
            f'<div class="sub{" mal" if sub_mal else ""}">{escape(sub)}</div></div><div class="esc">{esc_html}</div>'
            f'{c}{v}</div>')


def merito_leyenda(items: list[tuple[str, str]]) -> str:
    """Leyenda bajo la tabla: (marca, texto); marca = "o" (hueco), "f" (lleno) o "lp" (precio)."""
    return '<div class="em-mer-ley">' + "".join(f'<span><span class="{m}"></span>{escape(txt)}</span>'
                                                for m, txt in items) + "</div>"


def vacio(texto_html: str, alto: int) -> str:
    """Hueco de una figura que todavía no tiene nada que contar (mismo alto que la figura)."""
    t = tema()
    # una cascada en miniatura: total, dos cambios y el total final, sobre su línea base
    icono = (f'<svg width="88" height="56" viewBox="0 0 88 56" aria-hidden="true" fill="none" stroke="{t.GRIS}" '
             'stroke-width="1.2"><path d="M1 54.5H87"/><rect x="4" y="12" width="13" height="42"/>'
             '<rect x="27" y="12" width="13" height="13"/><rect x="50" y="25" width="13" height="9"/>'
             '<rect x="72" y="34" width="13" height="20"/>'
             '<path d="M17 12h10M40 25h10M63 34h9" stroke-dasharray="2 2"/></svg>')
    return f'<div class="em-vacio" style="height:{alto}px">{icono}<div>{texto_html}</div></div>'


def cabecera_expediente(num: int, nombre: str, col: str, sub_html: str, estampa: str, tono: str,
                        retraso: float = 0.0) -> str:
    """Número de expediente, nombre, datos básicos y estado de una empresa."""
    return (f'<div class="em-exp-cab"><div class="em-exp-ref">Expediente nº {num:02d}</div>'
            f'<div class="em-exp-tit"><i style="background:{col}"></i>{escape(nombre)}</div>'
            f'<div class="em-exp-sub">{sub_html}</div>'
            f'<div class="em-estampa {tono}" style="animation-delay:{retraso:.2f}s">{escape(estampa)}</div></div>')


def metricas(celdas: list[tuple]) -> str:
    """Franja de cifras de un expediente. celdas: (etiqueta, valor, ayuda[, clase])."""
    partes = []
    for c in celdas:
        etq, val, ayuda = c[:3]
        clase = f" {c[3]}" if len(c) > 3 and c[3] else ""
        tit = f' title="{escape(ayuda)}"' if ayuda else ""
        partes.append(f'<div{tit}><div class="l">{escape(etq)}</div><div class="v cx-a{clase}">{escape(val)}</div></div>')
    return f'<div class="em-exp-met">{"".join(partes)}</div>'


def pie(fecha: str) -> str:
    return (f'<div class="em-pie"><div class="em-cinta"></div><div class="em-pie-t">'
            f'<span>Expediente M · documento de trabajo</span><span>Emitido el {escape(fecha)}</span>'
            f'<span>Copia nº 1 de 1</span></div></div>')
