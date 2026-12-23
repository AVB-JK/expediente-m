"""Expediente M · simulador de mercado competitivo (Streamlit).

Ejecutar desde la carpeta del proyecto:
    .venv\\Scripts\\python.exe -m streamlit run simulador_mercado\\app.py

Dos temas, oscuro (por defecto) y claro, con el botón de la cabecera o ?tema=claro en la dirección. Los colores de
cada tema están en estilo.py; las tipografías, en simulador_mercado/.streamlit/config.toml.
"""
from __future__ import annotations

import io
import math
import random
import sys
from dataclasses import astuple
from datetime import datetime
from html import escape
from itertools import count
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from simulador_mercado import estilo, graficas, tema_sesion  # noqa: E402
from simulador_mercado.escenario import (CAMPOS_EMP, CAMPOS_GRP, TIPOS_MEDIDA, a_json, copiar_escenario,  # noqa: E402
                                         de_json, descripcion, empresa, escenario_inicial, grupo, intervencion,
                                         nueva_medida, tuplas)
from simulador_mercado.estilo import color  # noqa: E402
from simulador_mercado.formato import co, es, es_signo, tex  # noqa: E402
from simulador_mercado.modelo import (FORMAS_COSTE, FORMAS_DEMANDA, Empresa, Grupo, Intervencion, Mercado,  # noqa: E402
                                      aleatorizar)

st.set_page_config(page_title="Expediente M · Simulador de mercado", page_icon=str(Path(__file__).with_name("logo.svg")),
                   layout="wide", initial_sidebar_state="collapsed")
ss = st.session_state


# =============================================================================
# Tema: el de la sesión (o ?tema=claro). Los controles nativos de Streamlit lo reciben al empezar cada ejecución, sólo
# los de esta sesión (tema_sesion.py)
# =============================================================================
def cb_tema() -> None:
    ss.tema = "claro" if ss.tema == "oscuro" else "oscuro"
    st.query_params["tema"] = ss.tema


tema_sesion.instalar()
if "tema" not in ss:
    ss.tema = st.query_params.get("tema") if st.query_params.get("tema") in estilo.TEMAS else "oscuro"
    ss.tema_enviado = "oscuro"  # con el que arranca Streamlit (config.toml)
T = estilo.usar_tema(ss.tema)
if ss.tema_enviado != ss.tema:  # el navegador lo recibe al empezar la ejecución siguiente
    ss.tema_enviado = ss.tema
    st.rerun()


def cb_entrar() -> None:
    ss.dentro = ss.iris = True


# Pantalla de entrada, una vez por sesión (se salta con ?intro=0 en la dirección)
if not ss.get("dentro") and st.query_params.get("intro") != "0":
    st.markdown(estilo.css() + "\n" + estilo.portada(), unsafe_allow_html=True)
    st.button("Entrar", key="entrar", on_click=cb_entrar)
    st.html(estilo.JS_ENTRAR, unsafe_allow_javascript=True)
    st.stop()
# mismo elemento que la portada: al entrar se sustituye por la hoja de estilos (y el diafragma, la primera vez)
st.markdown(estilo.css() + ("\n" + estilo.IRIS if ss.pop("iris", False) else ""), unsafe_allow_html=True)
SIN = astuple(Intervencion())
CAMPOS_MED = ("activa", "unidad", "porcentaje", "valor", "compra")
NOMBRE_VISTA = {"A": "Escenario A", "B": "Escenario B", "comparar": "Comparar A y B"}
NOMBRE_PLAZO = {"corto": "Corto plazo", "largo": "Largo plazo"}


# =============================================================================
# Estado
# =============================================================================
def preparar(esc: dict) -> dict:
    esc.update(paso=None)
    return esc


if "escenarios" not in ss:
    ss.ids = count(1)
    a = escenario_inicial(ss.ids)
    ss.escenarios = {"A": preparar(a), "B": preparar(copiar_escenario(a, ss.ids))}
# un control segmentado deseleccionado (o que no se ha dibujado en la vista anterior) recupera su último valor
for k_, defecto in (("vista", "A"), ("comparar_con", "libre")):
    if ss.get(k_) is None:
        ss[k_] = ss.get(f"_{k_}", defecto)
    ss[f"_{k_}"] = ss[k_]


def clave(k: str, pref: str, d: dict, campo: str) -> str:
    return f"{k}_{pref}{d['id']}_{campo}"


def lista(E: dict, tipo: str) -> list[dict]:
    return E["empresas"] if tipo == "e" else E["grupos"]


def vacio(v) -> bool:
    return v is None or (isinstance(v, str) and not v.strip())


def sincronizar(k: str, E: dict) -> None:
    """Lo editado en los controles de las medidas pasa a los datos del escenario antes de calcular. Las empresas y
    los grupos no: se editan en un borrador que sólo cambia el mercado al pulsar «Aplicar cambios»."""
    for d in E["medidas"]:
        for c in CAMPOS_MED:
            kk = clave(k, "m", d, c)
            if kk in ss and not vacio(ss[kk]):
                d[c] = ss[kk]
    kp = f"{k}_plazo"
    if ss.get(kp) in ("corto", "largo"):
        E["plazo"] = ss[kp]
    else:
        ss[kp] = E["plazo"]


for k_, E_ in ss.escenarios.items():
    sincronizar(k_, E_)


CAMPOS = {"e": CAMPOS_EMP, "g": CAMPOS_GRP}
FORMAS = {"e": FORMAS_COSTE, "g": FORMAS_DEMANDA}
NOMBRE = {"e": "empresa", "g": "grupo"}


def nombre_libre(datos: list[dict], base: str) -> str:
    n, usados = len(datos) + 1, {d["nombre"] for d in datos}
    while f"{base} {n}" in usados:
        n += 1
    return f"{base} {n}"


def grupo_aleatorio(g: Grupo, forma: bool = True) -> Grupo:
    rng = random.Random()
    f = rng.choice(list(FORMAS_DEMANDA)) if forma else g.forma
    vals = {k: round(rng.uniform(*spec[4]), 4) for k, spec in FORMAS_DEMANDA[f]["params"].items()}
    return Grupo(g.nombre, f, vals["a"], vals["b"], float(vals.get("c", g.c)), float(round(rng.uniform(20, 150))))


def valores_azar(tipo: str, d: dict, forma: bool) -> dict:
    if tipo == "e":
        nueva = aleatorizar(empresa(d), random.Random(), forma=forma)
        return {c: getattr(nueva, c) for c in ("forma", "a", "b", "c", "CF", "capacidad")}
    nuevo = grupo_aleatorio(grupo(d), forma)
    return {c: getattr(nuevo, c) for c in ("forma", "a", "b", "c", "n")}


# ---------------------------------------------------------------- editor: un borrador por escenario y tipo
# El borrador guarda la empresa (o el grupo) que se edita: "d", los valores que se usan si un campo está vacío (se ven
# en gris); "orig", los del mercado (None si es nueva). Sus controles tienen claves propias, con una versión "v" que
# cambia al abrir otro borrador, así que nada de lo que se escribe toca el mercado hasta aplicarlo.
def borrador(k: str, tipo: str) -> dict | None:
    return ss.get(f"{k}_borrador_{tipo}")


def ed_clave(k: str, tipo: str, b: dict, c: str) -> str:
    return f"{k}_ed{tipo}{b['v']}_{c}"


def valores(k: str, tipo: str, b: dict) -> dict:
    """Lo que hay ahora en el editor: lo escrito en cada campo o, si está vacío, el valor que muestra en gris."""
    out = {"id": b["id"]}
    for c in CAMPOS[tipo]:
        v = ss.get(ed_clave(k, tipo, b, c))
        out[c] = b["d"][c] if vacio(v) else v
    return out


def cambios(tipo: str, b: dict, actual: dict) -> list[str]:
    if b["orig"] is None:
        return []
    def distinto(x, y):
        if isinstance(x, (int, float)) and isinstance(y, (int, float)):
            return abs(float(x) - float(y)) > 1e-12 * max(1.0, abs(float(y)))
        return x != y
    return [c for c in CAMPOS[tipo] if distinto(actual[c], b["orig"][c])]


def hay_cambios(k: str, tipo: str) -> bool:
    b = borrador(k, tipo)
    return b is not None and (b["orig"] is None or bool(cambios(tipo, b, valores(k, tipo, b))))


def abrir_borrador(k: str, tipo: str, d: dict, orig: dict | None, vacios: bool) -> None:
    """Abre el editor con esa empresa o grupo. vacios: los campos empiezan vacíos, con el valor por defecto en gris."""
    b = {"id": d["id"], "v": next(ss.ids), "d": dict(d), "orig": dict(orig) if orig else None}
    ss[f"{k}_borrador_{tipo}"] = b
    for c in CAMPOS[tipo]:
        ss[ed_clave(k, tipo, b, c)] = ("" if c == "nombre" else None) if vacios and c != "forma" else d[c]
    ss[f"{k}_editor_{tipo}"] = True  # despliega el editor


def libre_para_abrir(k: str, tipo: str) -> bool:
    """No se cambia de borrador si el abierto tiene cambios sin aplicar: se avisa."""
    if not hay_cambios(k, tipo):
        return True
    ss[f"{k}_aviso_{tipo}"] = ("Tienes cambios sin aplicar en «" + valores(k, tipo, borrador(k, tipo))["nombre"]
                               + "». Aplícalos o descártalos antes de abrir otra " + ("empresa." if tipo == "e"
                                                                                     else "vez el editor."))
    ss[f"{k}_editor_{tipo}"] = True
    return False


def cb_nuevo(k: str, tipo: str, azar: bool) -> None:
    """Empresa o grupo nuevo, en el editor. No entra en el mercado hasta aplicar los cambios."""
    if not libre_para_abrir(k, tipo):
        return
    datos = lista(ss.escenarios[k], tipo)
    if tipo == "e":
        d = {"id": next(ss.ids), "nombre": nombre_libre(datos, "Empresa"), "forma": "cuadratica", "a": 10.0, "b": 1.0,
             "c": 0.0, "CF": 100.0, "capacidad": 0.0, "n": 1}
    else:
        d = {"id": next(ss.ids), "nombre": nombre_libre(datos, "Grupo"), "forma": "lineal", "a": 30.0, "b": 0.25,
             "c": 150.0, "n": 100.0}
    if azar:
        d.update(valores_azar(tipo, d, forma=True))
    abrir_borrador(k, tipo, d, None, vacios=not azar)


def cb_editar_en(k: str, tipo: str, id_: int) -> None:
    if not libre_para_abrir(k, tipo):
        return
    d = next(x for x in lista(ss.escenarios[k], tipo) if x["id"] == id_)
    abrir_borrador(k, tipo, d, d, vacios=False)


def cb_cerrar(k: str, tipo: str) -> None:
    """Cierra el borrador sin aplicar nada; el editor vuelve a mostrar sus tres opciones."""
    ss.pop(f"{k}_borrador_{tipo}", None)


def cb_aplicar(k: str, tipo: str) -> None:
    b = borrador(k, tipo)
    if b is None:
        return
    actual = valores(k, tipo, b)
    datos = lista(ss.escenarios[k], tipo)
    if b["orig"] is None:
        datos.append(dict(actual))
        ss["_aviso_flotante"] = f"«{actual['nombre']}» añadid{'a' if tipo == 'e' else 'o'} al mercado"
    else:
        d = next((x for x in datos if x["id"] == b["id"]), None)
        if d is None:
            return
        n = len(cambios(tipo, b, actual))
        d.update(actual)
        ss["_aviso_flotante"] = f"«{actual['nombre']}»: {n} cambio{'s' if n != 1 else ''} aplicado{'s' if n != 1 else ''}"
    b["orig"] = dict(actual)  # sigue abierta, ya sin cambios pendientes


def cb_azar_borrador(k: str, tipo: str) -> None:
    b = borrador(k, tipo)
    vals = valores_azar(tipo, valores(k, tipo, b), bool(ss.get(f"{k}_azar_forma_{tipo}", False)))
    for c, v in vals.items():
        ss[ed_clave(k, tipo, b, c)] = v


def cb_copiar_en_borrador(k: str, tipo: str) -> None:
    b = borrador(k, tipo)
    origen = ss.get(f"{k}_copiar_de_{tipo}")
    o = next((x for x in lista(ss.escenarios[k], tipo) if x["id"] == origen), None)
    if o is None:
        return
    for c in CAMPOS[tipo]:
        if c != "nombre":
            ss[ed_clave(k, tipo, b, c)] = o[c]


def cb_forma_borrador(k: str, tipo: str) -> None:
    """Al cambiar la curva, sus parámetros vuelven a los valores por defecto de esa curva (en gris, por escribir)."""
    b = borrador(k, tipo)
    forma = ss[ed_clave(k, tipo, b, "forma")]
    vals = {p: spec[1] for p, spec in FORMAS[tipo][forma]["params"].items()}
    if tipo == "e" and forma == "constante" and float(valores(k, tipo, b)["capacidad"]) <= 0:
        vals["capacidad"] = 50.0
    b["d"].update(forma=forma, **vals)
    for c in vals:
        ss[ed_clave(k, tipo, b, c)] = None


def cb_duplicar_borrador(k: str, tipo: str) -> None:
    """Abre como nueva una copia de lo que hay en el editor; se añade al aplicar."""
    b = borrador(k, tipo)
    actual = valores(k, tipo, b)
    abrir_borrador(k, tipo, {**actual, "id": next(ss.ids), "nombre": actual["nombre"] + " (copia)"}, None, vacios=False)


def cb_eliminar(k: str, tipo: str, id_: int) -> None:
    E = ss.escenarios[k]
    datos = lista(E, tipo)
    if len(datos) <= 1:
        ss[f"{k}_aviso_{tipo}"] = "Tiene que quedar al menos " + ("una empresa." if tipo == "e" else "un grupo.")
        return
    nombre = next(x["nombre"] for x in datos if x["id"] == id_)
    datos[:] = [d for d in datos if d["id"] != id_]
    ss.pop(f"{k}_borrador_{tipo}", None)
    ss["_aviso_flotante"] = f"«{nombre}» eliminad{'a' if tipo == 'e' else 'o'} del mercado"


def cb_anadir_medida(k: str, tipo: str, p: float, X: float) -> None:
    E = ss.escenarios[k]
    E["medidas"].append(nueva_medida(tipo, next(ss.ids), p, X))
    E["paso"] = None


def cb_mover_medida(k: str, id_: int, delta: int) -> None:
    meds = ss.escenarios[k]["medidas"]
    i = next(j for j, m in enumerate(meds) if m["id"] == id_)
    j = i + delta
    if 0 <= j < len(meds):
        meds[i], meds[j] = meds[j], meds[i]


def cb_quitar_medida(k: str, id_: int) -> None:
    E = ss.escenarios[k]
    E["medidas"] = [m for m in E["medidas"] if m["id"] != id_]
    if E["paso"] is not None and E["paso"] > len(E["medidas"]):
        E["paso"] = None


def cb_quitar_todas(k: str) -> None:
    ss.escenarios[k]["medidas"] = []
    ss.escenarios[k]["paso"] = None


def cb_ver_paso(k: str, i: int) -> None:
    E = ss.escenarios[k]
    E["paso"] = None if i >= len(E["medidas"]) else i


def etiquetas_pestanas(E: dict) -> dict[str, str]:
    n_e, n_g = len(E["empresas"]), len(E["grupos"])
    return {"e": f"Empresas · {n_e}", "x": f"Expedientes · {n_e}", "g": f"Consumidores · {n_g}"}


def cb_editar(k: str, id_: int) -> None:
    """Desde un expediente: abre esa empresa en el editor de la pestaña Empresas."""
    E = ss.escenarios[k]
    cb_editar_en(k, "e", id_)
    ss[f"{k}_pestana"] = "e"
    ss[f"{k}_pestanas"] = etiquetas_pestanas(E)["e"]


def cb_copiar_escenario(origen: str, destino: str) -> None:
    ss.escenarios[destino] = preparar(copiar_escenario(ss.escenarios[origen], ss.ids))
    ss[f"{destino}_plazo"] = ss.escenarios[destino]["plazo"]


def cb_ejemplo(k: str) -> None:
    ss.escenarios[k] = preparar(escenario_inicial(ss.ids))
    ss[f"{k}_plazo"] = "corto"


def cb_abrir() -> None:
    archivo = ss.get("abrir_archivo")
    if archivo is None:
        return
    try:
        leidos = de_json(archivo.getvalue(), ss.ids)
    except ValueError as exc:
        ss.msg_abrir = f"No se ha podido abrir: {exc}."
        return
    for k, esc in leidos.items():
        ss.escenarios[k] = preparar(esc)
        ss[f"{k}_plazo"] = esc["plazo"]
    ss.msg_abrir = "Abierto: " + " y ".join(f"escenario {k}" for k in leidos) + "."


# =============================================================================
# Cálculo
# =============================================================================
@st.cache_resource(max_entries=512, show_spinner=False)
def calcular(emp: tuple, grp: tuple, plazo: str, iv: tuple):
    m = Mercado([Empresa(*e) for e in emp], [Grupo(*g) for g in grp], plazo)
    return m, m.resolver(Intervencion(*iv), _referencia=False)


def resolver(E: dict) -> tuple[Mercado, list[dict]]:
    """Mercado y resultado de cada paso: 0 = sin medidas; k = con las k primeras medidas activas.
    Una medida que no se puede aplicar (p. ej., precio mínimo por encima del máximo) se salta y se avisa."""
    emp, grp = tuplas(E)
    m, r0 = calcular(emp, grp, E["plazo"], SIN)
    r0.referencia = r0
    pasos = [{"iv": Intervencion(), "r": r0, "error": None}]
    validas: list[dict] = []
    for med in E["medidas"]:
        cand = validas + [med]
        iv = intervencion(cand)
        try:
            _, rk = calcular(emp, grp, E["plazo"], astuple(iv))
            rk.referencia = r0
            validas, err = cand, None
        except ValueError as exc:
            iv, rk, err = pasos[-1]["iv"], pasos[-1]["r"], str(exc)
        pasos.append({"iv": iv, "r": rk, "error": err})
    return m, pasos


def colores_validos(E: dict) -> tuple[list[str], list[str]]:
    ce = [color(i) for i, d in enumerate(E["empresas"]) if empresa(d).valida()]
    cg = [color(i) for i, d in enumerate(E["grupos"]) if not grupo(d).problemas() and float(d["n"]) > 0]
    return ce, cg


def paso_visto(E: dict, pasos: list[dict]) -> int:
    return len(pasos) - 1 if E["paso"] is None else min(E["paso"], len(pasos) - 1)


def base_de(pasos: list[dict], s: int) -> tuple:
    """Resultado con el que se compara el paso s, y su nombre."""
    if ss.comparar_con == "anterior" and s > 0:
        return pasos[s - 1]["r"], f"Paso {s - 1}" if s > 1 else "Libre"
    return pasos[0]["r"], "Libre"


calc = {k: resolver(E) for k, E in ss.escenarios.items()}


# =============================================================================
# Exportar
# =============================================================================
def filas_indicadores(r, base, nombre_base: str) -> list[dict]:
    datos = [("Precio que paga el consumidor (€)", r.p_c, base.p_c), ("Precio que recibe el productor (€)", r.p_s, base.p_s),
             ("Cantidad vendida", r.X, base.X), ("Cantidad producida", r.X_prod, base.X_prod),
             ("Excedente del consumidor (€)", r.EC, base.EC), ("Excedente del productor (€)", r.EP, base.EP),
             ("Saldo del Estado (€)", r.saldo_estado, base.saldo_estado), ("Excedente total (€)", r.ET, base.ET),
             ("Beneficio de las empresas (€)", r.beneficios, base.beneficios)]
    return [{"Indicador": n, "Valor": v, nombre_base: b, "Diferencia": v - b} for n, v, b in datos]


def a_csv(filas: list[dict]) -> bytes:
    buf = io.StringIO()
    pd.DataFrame(filas).to_csv(buf, sep=";", decimal=",", index=False)
    return buf.getvalue().encode("utf-8-sig")


# =============================================================================
# Cabecera: emblema, escenario y plazo, archivo y tema, en una fila; debajo, el filete de latón
# =============================================================================
vista = ss.vista
with st.container(key="cabecera"):
    c_marca, c_vista, c_plazo, c_acc = st.columns([2.5, 2.4, 1.5, 2.3], vertical_alignment="center")
    c_marca.markdown(estilo.cabecera(), unsafe_allow_html=True)
    c_vista.segmented_control("Escenario", list(NOMBRE_VISTA), key="vista", format_func=NOMBRE_VISTA.get,
                              label_visibility="collapsed")
    if vista in ("A", "B"):
        c_plazo.segmented_control("Plazo", ["corto", "largo"], key=f"{vista}_plazo", format_func=NOMBRE_PLAZO.get,
                                  label_visibility="collapsed")
    with c_acc, st.container(horizontal=True, horizontal_alignment="right", vertical_alignment="center", gap="small"):
        st.download_button("Guardar", data=a_json({k: E for k, E in ss.escenarios.items()}).encode("utf-8"),
                           file_name="expediente_m.json", mime="application/json", icon=":material/save:",
                           type="tertiary", help="Guarda los dos escenarios en un archivo JSON.")
        with st.popover("Abrir", icon=":material/folder_open:", type="tertiary"):
            st.file_uploader("Archivo guardado con «Guardar» (.json)", type=["json"], key="abrir_archivo",
                             on_change=cb_abrir)
            if ss.get("msg_abrir"):
                st.caption(ss.msg_abrir)
            if vista in ("A", "B"):
                st.button(f"Volver al ejemplo en el escenario {vista}", on_click=cb_ejemplo, args=(vista,),
                          icon=":material/restart_alt:", width="stretch")
        with st.popover("Exportar", icon=":material/download:", type="tertiary"):
            if vista in ("A", "B"):
                E_, (m_, pasos_) = ss.escenarios[vista], calc[vista]
                s_ = paso_visto(E_, pasos_)
                base_, nb_ = base_de(pasos_, s_)
                st.download_button("Indicadores (CSV)", a_csv(filas_indicadores(pasos_[s_]["r"], base_, nb_)),
                                   file_name=f"indicadores_{vista}.csv", mime="text/csv", width="stretch")
                st.download_button("Empresas (CSV)", a_csv([
                    {"Empresa": re.empresa.nombre, "Nº": re.empresa.n, "Curva": FORMAS_COSTE[re.empresa.forma]["nombre"],
                     "Producción de cada una": re.q, "Ingreso de cada una (€)": re.ingreso, "Coste variable (€)": re.CV,
                     "Coste fijo (€)": re.CF_pagado, "Beneficio de cada una (€)": re.beneficio,
                     "Produce": "sí" if re.activa else "no"}
                    for re in pasos_[s_]["r"].empresas]), file_name=f"empresas_{vista}.csv", mime="text/csv",
                    width="stretch")
            else:
                rA, rB = (calc[x][1][paso_visto(ss.escenarios[x], calc[x][1])]["r"] for x in ("A", "B"))
                st.download_button("Comparación A y B (CSV)", a_csv([
                    {"Indicador": f["Indicador"], "A": f["Valor"], "B": g["Valor"], "B − A": g["Valor"] - f["Valor"]}
                    for f, g in zip(filas_indicadores(rA, rA, "A"), filas_indicadores(rB, rB, "B"))]),
                    file_name="comparacion_A_B.csv", mime="text/csv", width="stretch")
            st.caption("Cada gráfica se descarga como imagen con el icono de cámara que aparece al pasar el ratón.")
        st.button(":material/light_mode:" if T.oscuro else ":material/dark_mode:", key="tema_btn", on_click=cb_tema,
                  type="tertiary", help="Modo claro" if T.oscuro else "Modo oscuro")


# =============================================================================
# Piezas de la vista de un escenario
# =============================================================================
def kpis(r, base, nombre_base: str, sin_medidas: bool) -> str:
    """El precio que paga el consumidor es siempre protagonista; el otro, la cantidad en el mercado libre o la
    pérdida de bienestar cuando una medida la provoca. El resto va en la banda compacta, en orden fijo. Sólo se
    escribe la diferencia de lo que cambia; las cifras a cero que no cambian se apagan."""
    perdida = r.perdida
    hay_perdida = perdida > 1e-6 * max(1, abs(r.ET))
    cambios = []

    def celda(etq, v, vb, bueno=None, dec=2, euro=True, ayuda="", hero=False):
        d = v - vb
        igual = abs(d) <= 1e-9 * max(1.0, abs(vb))
        cambios.append(not igual)
        texto = "" if igual else es_signo(d, dec)
        clase = "" if igual or bueno is None else ("sube" if (d > 0) == bueno else "baja")
        return {"l": etq, "v": es(v, dec) + (" €" if euro else ""), "d": texto, "c": clase, "ayuda": ayuda,
                "hero": hero, "cero": igual and abs(v) <= 1e-9}

    celdas = [
        celda("Precio al consumidor", r.p_c, base.p_c, hero=True),
        celda("Precio al productor", r.p_s, base.p_s),
        celda("Cantidad vendida", r.X, base.X, euro=False, hero=not hay_perdida),
        celda("Exc. del consumidor", r.EC, base.EC, bueno=True, ayuda="Lo que los consumidores valoran lo que compran "
              "por encima de lo que pagan."),
        celda("Exc. del productor", r.EP, base.EP, bueno=True, ayuda="Ingresos menos costes variables (a largo plazo, "
              "menos también los costes fijos)."),
        celda("Saldo del Estado", r.saldo_estado, base.saldo_estado, bueno=True,
              ayuda="Recaudación de impuestos menos subvenciones y compras públicas."),
        celda("Excedente total", r.ET, base.ET, bueno=True, ayuda="Consumidor + productor + Estado."),
        {"l": "Pérdida de bienestar", "v": es(max(perdida, 0.0)) + " €", "alerta": hay_perdida, "hero": hay_perdida,
         "d": "frente al mercado libre" if hay_perdida else ("" if perdida >= -1e-9 else f"ganancia de {es(-perdida)} €"),
         "cero": not hay_perdida and abs(perdida) <= 1e-6 * max(1, abs(r.ET)),
         "ayuda": "Excedente total sin medidas menos el de la situación que se ve."},
    ]
    if not any(cambios):  # nada cambia: una sola nota, en la primera cifra
        celdas[0]["d"] = "mercado libre" if sin_medidas else (
            "igual que el mercado libre" if nombre_base == "Libre" else f"igual que el {nombre_base.lower()}")
    return estilo.kpis(animar(celdas))


def animar(celdas: list[dict]) -> list[dict]:
    """Marca las cifras que han cambiado desde la última vez que se dibujaron, para que se «descifren».
    Se alterna entre dos animaciones iguales para que vuelva a empezar si cambia dos veces seguidas."""
    prev = ss.setdefault("_kpis_previos", {})
    for c in celdas:
        v_prev, par = prev.get(c["l"], (None, 1))
        if c["v"] != v_prev:
            par = 1 - par
            c["anim"] = "cx-a" if par == 0 else "cx-b"
        prev[c["l"]] = (c["v"], par)
    return celdas


def etiqueta_paso(i: int, med: dict, error: bool) -> str:
    """Texto de la pastilla de una medida: «01 Impuesto · 10 €/u» (tachado si está desactivada)."""
    texto = f"{TIPOS_MEDIDA[med['tipo']]['nombre']} · {descripcion(med)}"
    if not med["activa"]:
        texto = f"~~{texto}~~"
    return ("⚠ " if error else "") + f"`{i:02d}` {texto}"


def editar_medida(k: str, med: dict, i: int, n: int, paso: dict, sel: bool) -> None:
    """Contenido del desplegable de una medida: resultado, valores y acciones."""
    spec, t = TIPOS_MEDIDA[med["tipo"]], med["tipo"]
    r = paso["r"]
    res = (f"p <b>{es(r.p_c)} €</b> · X <b>{es(r.X, 1)}</b>" if med["activa"] else "desactivada: no cuenta")
    st.markdown(f'<div class="em-paso-res"><b>{spec["nombre"]}</b> · paso {i} de {n} · {res}</div>',
                unsafe_allow_html=True)
    if paso["error"]:
        st.markdown(f'<div class="em-error">No se aplica: {escape(paso["error"])}.</div>', unsafe_allow_html=True)
    for c in CAMPOS_MED:
        if clave(k, "m", med, c) not in ss:
            ss[clave(k, "m", med, c)] = med[c]
    if t in ("impuesto", "subvencion"):
        c1, c2 = st.columns(2)
        c1.number_input("Por unidad (€)", min_value=0.0, step=1.0, key=clave(k, "m", med, "unidad"), format="%.2f")
        c2.number_input("Ad valorem (%)", min_value=0.0, max_value=500.0 if t == "impuesto" else 95.0,
                        step=1.0, key=clave(k, "m", med, "porcentaje"), format="%.1f",
                        help="Porcentaje sobre el precio que recibe el productor.")
    elif t in ("precio_maximo", "precio_minimo"):
        st.number_input("Precio (€)", min_value=0.0, step=1.0, key=clave(k, "m", med, "valor"), format="%.2f",
                        help=spec["ayuda"])
        if t == "precio_minimo":
            st.checkbox("El Estado compra lo que sobra", key=clave(k, "m", med, "compra"))
    else:
        st.number_input("Unidades como máximo", min_value=0.0, step=10.0, key=clave(k, "m", med, "valor"),
                        format="%.1f")
    with st.container(horizontal=True, vertical_alignment="center", gap="small"):
        st.button("Ver este paso", key=f"{k}_ver_{med['id']}", on_click=cb_ver_paso, args=(k, i),
                  icon=":material/visibility:", disabled=sel, type="tertiary",
                  help="Ya en pantalla" if sel else "El mercado con las medidas hasta aquí")
        st.button("Antes", key=f"{k}_sub_{med['id']}", on_click=cb_mover_medida, args=(k, med["id"], -1),
                  icon=":material/arrow_back:", disabled=i == 1, type="tertiary")
        st.button("Después", key=f"{k}_baj_{med['id']}", on_click=cb_mover_medida, args=(k, med["id"], 1),
                  icon=":material/arrow_forward:", disabled=i == n, type="tertiary")
        st.toggle("Activa", key=clave(k, "m", med, "activa"), help="Desactivarla sin borrarla")
        st.button("Quitar", key=f"{k}_quitar_{med['id']}", on_click=cb_quitar_medida, args=(k, med["id"]),
                  icon=":material/close:", type="tertiary")
    for c in CAMPOS_MED:
        if not vacio(ss[clave(k, "m", med, c)]):
            med[c] = ss[clave(k, "m", med, c)]


def linea_medidas(k: str, E: dict, pasos: list[dict], s: int) -> None:
    """Cadena de medidas: «Mercado libre → 01 Impuesto → 02 Precio máximo», en orden de aplicación. Cada pastilla
    abre sus valores y acciones; la del paso en pantalla va en latón y las desactivadas, tachadas."""
    n = len(E["medidas"])
    with st.container(key=f"medidas_{k}"):
        izq, der = st.columns([4.4, 1.9], vertical_alignment="center", gap="medium")
        with izq, st.container(horizontal=True, vertical_alignment="center", gap="small", key=f"cadena_{k}"):
            st.markdown('<div class="em-eti">Medidas</div>', unsafe_allow_html=True, width="content")
            st.button("Mercado libre", key=f"{k}_ver_0", on_click=cb_ver_paso, args=(k, 0),
                      type="primary" if s == 0 else "secondary", help="El mercado sin ninguna medida")
            for i, med in enumerate(E["medidas"], 1):
                sel, on = i == s, bool(med["activa"])
                st.markdown('<span class="em-flecha">→</span>', unsafe_allow_html=True, width="content")
                with st.popover(etiqueta_paso(i, med, bool(pasos[i]["error"])), key=f"{k}_pop_{med['id']}",
                                type="primary" if sel else ("secondary" if on else "tertiary")):
                    editar_medida(k, med, i, n, pasos[i], sel)
            r_fin = pasos[-1]["r"]
            with st.popover("Añadir medida", icon=":material/add:", type="tertiary"):
                for tipo, spec in TIPOS_MEDIDA.items():
                    st.button(spec["nombre"], key=f"{k}_add_{tipo}", icon=spec["icono"], on_click=cb_anadir_medida,
                              args=(k, tipo, r_fin.p_c, r_fin.X), width="stretch", help=spec["ayuda"])
            if n and s < n:
                st.button("Ver el último paso", key=f"{k}_ver_fin", on_click=cb_ver_paso, args=(k, n),
                          icon=":material/last_page:", type="tertiary")
            if n:
                st.button("Quitar todas", key=f"{k}_quitar_todas", on_click=cb_quitar_todas, args=(k,),
                          icon=":material/delete_sweep:", type="tertiary")
        if n:
            with der, st.container(horizontal=True, horizontal_alignment="right", vertical_alignment="center",
                                   gap="small"):
                st.markdown('<div class="em-eti">Diferencias frente a</div>', unsafe_allow_html=True, width="content")
                st.segmented_control("Diferencias frente a", ["libre", "anterior"], key="comparar_con",
                                     format_func={"libre": "Mercado libre", "anterior": "Paso anterior"}.get,
                                     label_visibility="collapsed",
                                     help="Con qué se comparan las cifras, las flechas de las gráficas y la cascada.")
    for i, med in enumerate(E["medidas"], 1):
        if pasos[i]["error"]:
            st.markdown(f'<div class="em-error">{i:02d} · {TIPOS_MEDIDA[med["tipo"]]["nombre"]}: no se aplica '
                        f'({escape(pasos[i]["error"])}).</div>', unsafe_allow_html=True)


def tarjeta(clave_: str, titulo: str, num: int | None = None, detalle: str = "", ayuda: str = ""):
    """Figura: título, con su explicación en un «i»."""
    cont = st.container(key=f"tarjeta_{clave_}")
    cont.markdown(estilo.titulo(titulo, num, detalle, ayuda), unsafe_allow_html=True)
    return cont, False


def desglose(clave_: str, etiqueta: str, items: list[tuple[str, str]]) -> None:
    """Interruptor bajo una figura para dibujar también la curva de cada empresa o grupo, con su leyenda al lado.
    La figura lee su valor antes de dibujarse (ss[f"desglose_{clave_}"])."""
    with st.container(horizontal=True, vertical_alignment="center", gap="medium"):
        st.toggle(etiqueta, key=f"desglose_{clave_}")
        if ss.get(f"desglose_{clave_}"):
            st.markdown(estilo.leyenda([(c, n, "linea") for c, n in items]), unsafe_allow_html=True)


# =============================================================================
# Tablas y fichas
# =============================================================================
def nombre_curva(nombre: str) -> str:
    """«Cúbica (costes en U)» → «cúbica»; «CMg constante (con capacidad)» → «CMg constante»."""
    corto = nombre.split(" (")[0]
    return corto[0].lower() + corto[1:] if len(corto) > 1 and corto[1].islower() else corto


def escala(valores: list[float], p: float) -> tuple[float, list[tuple[float, str]]]:
    """Escala de precios común a todas las filas: llega algo más allá del mayor valor, sin estirarse por uno muy
    alejado (más de 2,5 veces el precio): ése se dibuja en el borde."""
    finitos = [v for v in valores if math.isfinite(v)]
    tope = max([p, *finitos, 1e-9]) * 1.08
    tope = min(tope, max(p * 2.5, max([v for v in finitos if v <= p * 2.5], default=p) * 1.08, 1e-9))
    fin, marcas = estilo.escala_precios(tope)
    dec = 0 if all(abs(m - round(m)) < 1e-9 for m in marcas) else 2
    return fin, [(m, es(m, dec) + (" €" if i == len(marcas) - 1 else "")) for i, m in enumerate(marcas)]


def fila_clicable(k: str, tipo: str, id_: int, nombre: str, html: str) -> None:
    """Una fila de la tabla: toda ella es un botón (transparente, encima) que la abre en el editor."""
    with st.container(key=f"{k}_fila_{tipo}_{id_}", gap=None):
        st.markdown(html, unsafe_allow_html=True)
        st.button(f"Editar {nombre}", key=f"{k}_filabtn_{tipo}_{id_}", on_click=cb_editar_en, args=(k, tipo, id_))


def tabla_empresas(k: str, E: dict, r) -> None:
    """Orden de mérito: las empresas, de la más barata a la más cara, sobre una escala de precios con el que reciben.
    A corto plazo producen si el precio supera su precio de cierre; a largo, si supera su umbral de rentabilidad."""
    plazo, datos = E["plazo"], E["empresas"]
    res = resultados_por_id(E, r)
    p = r.p_s
    b = borrador(k, "e")
    filas = []
    for i, d in enumerate(datos):
        e = empresa(d)
        if e.valida():
            pc, pr = e.minimo_CVMe()[1], e.minimo_CMe()[1]
            filas.append(((pc if plazo == "corto" else pr), pr, i, d, e, pc, pr))
        else:
            filas.append((math.inf, math.inf, i, d, e, None, None))
    filas.sort(key=lambda f_: (f_[0], f_[1], f_[2]))
    fin, marcas = escala([x for f_ in filas for x in (f_[5], f_[6]) if x is not None], p)
    activas = sum(1 for d in datos if d["id"] in res and res[d["id"]].activa)
    st.markdown(estilo.titulo("Orden de mérito", detalle=f"{activas} de {len(datos)} tipos producen · pulsa una fila "
                              "para editarla", define="Empresas ordenadas de menor a mayor coste: si sube el precio, "
                              "entran a producir en este orden."), unsafe_allow_html=True)
    with st.container(key=f"{k}_merito_e", gap=None):
        st.markdown(estilo.merito_cabecera(("Empresa", "Cuota de producción", "Beneficio total"), fin, marcas, p,
                                           f"precio {es(p)} €"), unsafe_allow_html=True)
        for _, _, i, d, e, pc, pr in filas:
            col = color(i)
            curva = nombre_curva(FORMAS_COSTE[e.forma]["nombre"]) if e.forma in FORMAS_COSTE else e.forma
            sub = (f"{e.n} × {curva} · CF {es(e.CF)} €" + (f" · cap. {es(e.capacidad, 1)}" if e.capacidad > 0 else ""))
            re = res.get(d["id"])
            sel = b is not None and b["id"] == d["id"]
            if pr is None or re is None:
                html = estilo.merito_fila(col, e.nombre, "datos no válidos: ábrela para corregirlos",
                                          estilo.escalon(col, fin, p, None), None, "", "", "—", "", sel=sel,
                                          apagada=True, sub_mal=True)
            else:
                if plazo == "corto":
                    esc = estilo.escalon(col, fin, p, pr, pc, f"{es(pc)} – {es(pr)} €")
                else:
                    esc = estilo.escalon(col, fin, p, pr, None, f"{es(pr)} €")
                total = e.n * re.beneficio
                if re.activa and r.X_prod > 0:
                    cuota = 100 * e.n * re.q / r.X_prod
                    cuota_txt, cuota_sub = f"{es(cuota, 1)} %", f"q {es(re.q)}" + (" cada una" if e.n > 1 else "")
                else:
                    cuota, cuota_txt, cuota_sub = None, "no produce", ""
                valor_sub = (f"{es(re.beneficio)} € cada una" if e.n > 1 else "") if re.activa else ""
                if re.activa and re.beneficio < -1e-9:
                    valor_sub = ("con pérdidas · " + valor_sub) if valor_sub else "con pérdidas"
                html = estilo.merito_fila(col, e.nombre, sub, esc, cuota, cuota_txt, cuota_sub, f"{es(total)} €",
                                          valor_sub, baja=total < -1e-9, sel=sel, apagada=not re.activa)
            fila_clicable(k, "e", d["id"], e.nombre, html)
        ley = ([("o", "precio de cierre: por encima, produce"), ("f", "umbral de rentabilidad: por encima, gana dinero")]
               if plazo == "corto" else [("f", "umbral de rentabilidad: por encima, produce y gana dinero")])
        st.markdown(estilo.merito_leyenda(ley + [("lp", "precio que reciben las empresas")]), unsafe_allow_html=True)


def tabla_grupos(k: str, E: dict, r) -> None:
    """Disposición a pagar: los grupos, del que más pagaría al que menos, con el precio que pagan los consumidores."""
    datos = E["grupos"]
    p = r.p_c
    b = borrador(k, "g")
    filas = []
    for i, d in enumerate(datos):
        g = grupo(d)
        ok = not g.problemas()
        filas.append((-(g.precio_reserva if ok else -math.inf), i, d, g, ok))
    filas.sort(key=lambda f_: (f_[0], f_[1]))
    fin, marcas = escala([f_[3].precio_reserva for f_ in filas if f_[4]], p)
    total = sum(float(f_[3].Q(p)) for f_ in filas if f_[4])
    compran = sum(1 for f_ in filas if f_[4] and float(f_[3].Q(p)) > 1e-12)
    st.markdown(estilo.titulo("Disposición a pagar", detalle=f"{compran} de {len(datos)} grupos compran · pulsa una "
                              "fila para editarla", define="Grupos ordenados de mayor a menor precio de reserva: si "
                              "baja el precio, entran a comprar en este orden."), unsafe_allow_html=True)
    with st.container(key=f"{k}_merito_g", gap=None):
        st.markdown(estilo.merito_cabecera(("Grupo", "Cuota de la compra", "Compra del grupo"), fin, marcas, p,
                                           f"precio {es(p)} €"), unsafe_allow_html=True)
        for _, i, d, g, ok in filas:
            col = color(i)
            sub = f"{es(g.n, 0)} consumidores · demanda {nombre_curva(FORMAS_DEMANDA[g.forma]['nombre'])}" \
                if g.forma in FORMAS_DEMANDA else f"{es(g.n, 0)} consumidores"
            sel = b is not None and b["id"] == d["id"]
            if not ok:
                html = estilo.merito_fila(col, g.nombre, "datos no válidos: ábrelo para corregirlos",
                                          estilo.escalon(col, fin, p, None), None, "", "", "—", "", sel=sel,
                                          apagada=True, sub_mal=True)
            else:
                pr = g.precio_reserva
                esc = estilo.escalon(col, fin, p, pr, None, f"{es(pr)} €" if math.isfinite(pr) else "sin límite")
                Q, q = float(g.Q(p)), float(g.q(p))
                if Q > 1e-12 and total > 0:
                    cuota, cuota_txt, cuota_sub = 100 * Q / total, f"{es(100 * Q / total, 1)} %", f"q {es(q)} cada uno"
                else:
                    cuota, cuota_txt, cuota_sub = None, "no compra", ""
                html = estilo.merito_fila(col, g.nombre, sub, esc, cuota, cuota_txt, cuota_sub, es(Q), "",
                                          sel=sel, apagada=Q <= 1e-12)
            fila_clicable(k, "g", d["id"], g.nombre, html)
        st.markdown(estilo.merito_leyenda([("f", "precio de reserva: por debajo, el grupo compra"),
                                           ("lp", "precio que pagan los consumidores")]), unsafe_allow_html=True)


def gris(v, fmt: str) -> str:
    """Valor por defecto, tal y como lo escribiría el control (se ve en gris cuando el control está vacío)."""
    return fmt % v


ETIQUETA_CAMPO = {"e": {"nombre": "nombre", "n": "nº de empresas", "forma": "curva", "CF": "coste fijo",
                        "capacidad": "capacidad"},
                  "g": {"nombre": "nombre", "n": "nº de consumidores", "forma": "curva de demanda"}}


def campos_editor(k: str, tipo: str, b: dict) -> None:
    """Campos del borrador. Uno vacío muestra en gris el valor que se usa."""
    formas, d = FORMAS[tipo], b["d"]
    kk = lambda c: ed_clave(k, tipo, b, c)  # noqa: E731
    forma = ss.get(kk("forma")) or d["forma"]
    st.text_input("Nombre", key=kk("nombre"), placeholder=d["nombre"])
    if tipo == "e":
        st.number_input("Número de empresas idénticas a esta", min_value=1, step=1, key=kk("n"),
                        placeholder=gris(int(d["n"]), "%d"),
                        help="Para estudiar muchas empresas iguales sin añadirlas una a una.")
        st.selectbox("Curva de costes que sigue", list(formas), key=kk("forma"),
                     format_func=lambda f: formas[f]["nombre"], on_change=cb_forma_borrador, args=(k, tipo))
        st.caption(f"${formas[forma]['CV']} \\qquad {formas[forma]['CMg']}$")
    else:
        st.number_input("Número de consumidores iguales", min_value=0.0, step=10.0, key=kk("n"),
                        placeholder=gris(float(d["n"]), "%.2f"))
        st.selectbox("Curva de demanda de cada consumidor", list(formas), key=kk("forma"),
                     format_func=lambda f: formas[f]["nombre"], on_change=cb_forma_borrador, args=(k, tipo))
        st.caption(f"${formas[forma]['q']}$")
    params = formas[forma]["params"]
    for col, (p, (etq, _, minimo, paso, _)) in zip(st.columns(len(params)), params.items()):
        col.number_input(etq, min_value=minimo, step=paso, key=kk(p), format="%.4g", placeholder=gris(float(d[p]), "%.4g"))
    if tipo == "e":
        c1, c2 = st.columns(2)
        c1.number_input("Coste fijo CF (€)", min_value=0.0, step=10.0, key=kk("CF"), placeholder=gris(float(d["CF"]), "%.2f"))
        c2.number_input("Capacidad máxima", min_value=0.0, step=5.0, key=kk("capacidad"),
                        placeholder=gris(float(d["capacidad"]), "%.2f"),
                        help="Unidades por empresa; 0 = sin límite. Con CMg constante es obligatoria.")


def acciones_borrador(k: str, tipo: str, b: dict, actual: dict, datos: list[dict]) -> None:
    """Sobre el borrador: aleatorizar, copiar de otra, duplicar (como nueva) y eliminar (ésta sí, al momento)."""
    nuevo = b["orig"] is None
    otros = [x for x in datos if x["id"] != b["id"]]
    with st.container(horizontal=True, horizontal_alignment="right", vertical_alignment="center", gap="small"):
        st.button("Aleatorizar", key=f"{k}_azar1_{tipo}", on_click=cb_azar_borrador, args=(k, tipo),
                  icon=":material/shuffle:", type="tertiary", help="Valores al azar en el editor (sin aplicar).")
        st.checkbox("también la curva", key=f"{k}_azar_forma_{tipo}")
        if otros:
            with st.popover("Copiar de…", icon=":material/input:", type="tertiary"):
                nombres = {x["id"]: x["nombre"] for x in otros}
                st.selectbox("Copiar las características de", list(nombres), key=f"{k}_copiar_de_{tipo}",
                             format_func=nombres.get)
                st.button("Copiar en el editor", key=f"{k}_copiar_{tipo}", on_click=cb_copiar_en_borrador,
                          args=(k, tipo), icon=":material/input:", width="stretch")
        if not nuevo:
            st.button("Duplicar", key=f"{k}_dup_{tipo}", on_click=cb_duplicar_borrador, args=(k, tipo),
                      icon=":material/content_copy:", type="tertiary",
                      help="Abre una copia como nueva; se añade al mercado al aplicar.")
            with st.popover("Eliminar", icon=":material/delete:", type="tertiary"):
                if len(datos) <= 1:
                    st.markdown(f"Tiene que quedar al menos {'una empresa' if tipo == 'e' else 'un grupo'}.")
                else:
                    st.markdown(f"Se quita «{escape(b['orig']['nombre'])}» del mercado ahora mismo.")
                    st.button("Eliminar del mercado", key=f"{k}_del_{tipo}", on_click=cb_eliminar,
                              args=(k, tipo, b["id"]), icon=":material/delete:", width="stretch")


def mercado_con(E: dict, tipo: str, actual: dict, s: int):
    """El mercado (en el mismo paso de medidas) como quedaría al aplicar el borrador."""
    datos = lista(E, tipo)
    nuevos = [dict(actual) if d["id"] == actual["id"] else d for d in datos]
    if all(d["id"] != actual["id"] for d in datos):
        nuevos.append(dict(actual))
    E2 = {**E, ("empresas" if tipo == "e" else "grupos"): nuevos}
    try:
        _, pasos2 = resolver(E2)
    except (ValueError, ZeroDivisionError, OverflowError):
        return E2, None
    return E2, pasos2[min(s, len(pasos2) - 1)]["r"]


def impacto(r, r2) -> str:
    """Qué cambia en el mercado al aplicar: precio, cantidad y excedente total."""
    partes = []
    for nombre, a, b_, euro in (("el precio", r.p_c, r2.p_c, True), ("la cantidad", r.X, r2.X, False),
                                ("el excedente total", r.ET, r2.ET, True)):
        if abs(a - b_) > 1e-9 * max(1.0, abs(a)):
            u = " €" if euro else ""
            partes.append(f"{nombre} pasa de <b>{es(a)}{u}</b> a <b>{es(b_)}{u}</b>")
    return ("Al aplicar, " + ", ".join(partes[:-1]) + (" y " if len(partes) > 1 else "") + partes[-1] + "."
            if partes else "")


def editor(k: str, tipo: str, E: dict, r, s: int) -> None:
    """Desplegable de edición bajo la tabla. Sin borrador: añadir, al azar o editar. Con borrador: sus campos, la vista
    previa (fórmulas y gráfica cambian al escribir) y «Aplicar cambios», lo único que cambia el mercado."""
    datos = lista(E, tipo)
    ids = [d["id"] for d in datos]
    nombre = NOMBRE[tipo]
    b = borrador(k, tipo)
    if b is not None and b["orig"] is not None and b["id"] not in ids:  # ya no está en el mercado
        ss.pop(f"{k}_borrador_{tipo}", None)
        b = None
    titulo = "Editor de empresas" if tipo == "e" else "Editor de grupos de consumidores"
    with st.expander(titulo, expanded=True, key=f"{k}_editor_{tipo}", on_change="rerun", icon=":material/edit_note:"):
        aviso = ss.pop(f"{k}_aviso_{tipo}", None)
        if aviso:
            st.markdown(f'<div class="em-error">{aviso}</div>', unsafe_allow_html=True)
        if b is None:
            st.markdown(f'<div class="em-ed-vacio">Añade {"una" if tipo == "e" else "un"} {nombre} '
                        f'{"nueva" if tipo == "e" else "nuevo"}, crea {"una" if tipo == "e" else "uno"} al azar o '
                        f'edita {"una" if tipo == "e" else "uno"} de la tabla (también al pulsar su fila). Nada '
                        f'cambia en el mercado hasta pulsar <b>Aplicar cambios</b>.</div>', unsafe_allow_html=True)
            with st.container(horizontal=True, vertical_alignment="center", gap="small"):
                st.button(f"Añadir {nombre}", key=f"{k}_nuevo_{tipo}", on_click=cb_nuevo, args=(k, tipo, False),
                          icon=":material/add:")
                st.button("Al azar", key=f"{k}_nuevoazar_{tipo}", on_click=cb_nuevo, args=(k, tipo, True),
                          icon=":material/casino:")
                with st.popover("Editar", icon=":material/edit:"):
                    for i, d in enumerate(datos):
                        st.button(d["nombre"], key=f"{k}_abrir_{tipo}_{d['id']}", on_click=cb_editar_en,
                                  args=(k, tipo, d["id"]), type="tertiary", width="stretch")
            return

        actual = valores(k, tipo, b)
        nuevo = b["orig"] is None
        camb = cambios(tipo, b, actual)
        col = color(ids.index(b["id"]) if b["id"] in ids else len(ids))
        modo = ("Nueva " if tipo == "e" else "Nuevo ") + nombre if nuevo else "Editando"
        c1, c2 = st.columns([1, 1.9], vertical_alignment="center")
        c1.markdown(f'<div class="em-ed-tit"><span class="pt" style="background:{col}"></span><span class="modo">{modo}'
                    f'</span><span class="nom">{escape(str(actual["nombre"]))}</span></div>', unsafe_allow_html=True)
        with c2:
            acciones_borrador(k, tipo, b, actual, datos)
        # campos con cambios sin aplicar: filete de latón a la izquierda del campo y un punto junto a su nombre
        if camb:
            cl = [f".st-key-{ed_clave(k, tipo, b, c)}" for c in camb]
            caja = ", ".join(f'{c} [data-testid="stNumberInputContainer"], {c} [data-testid="stTextInputRootElement"]'
                             for c in cl)
            eti = ", ".join(f'{c} [data-testid="stWidgetLabel"] p::after' for c in cl)
            st.markdown(f'<style>{caja} {{ box-shadow: inset 3px 0 0 {T.ORO}; }} '
                        f'{eti} {{ content: "  ●  sin aplicar"; color: {T.ORO_CLARO}; font-size: 11.5px; }}</style>',
                        unsafe_allow_html=True)

        izq, der = st.columns([1, 1.55], gap="large")
        E2, r2 = mercado_con(E, tipo, actual, s)
        if tipo == "e":
            e = empresa(actual)
            valido = e.valida()
        else:
            g = grupo(actual)
            valido = not g.problemas()
        with izq:
            campos_editor(k, tipo, b)
            if not valido:
                estado = '<span class="mal">Corrige los datos marcados para poder aplicarlos.</span>'
            elif nuevo:
                estado = (f"«{escape(str(actual['nombre']))}» todavía no está en el mercado: entra al aplicar los "
                          "cambios.")
            elif camb:
                et = ETIQUETA_CAMPO[tipo]
                params = FORMAS[tipo].get(actual["forma"], {}).get("params", {})
                nombres = [et.get(c) or params.get(c, (c,))[0] for c in camb]
                estado = (f"<b>{len(camb)} cambio{'s' if len(camb) > 1 else ''} sin aplicar</b>: "
                          + ", ".join(nombres) + ".")
            else:
                estado = "Sin cambios por aplicar."
            if valido and r2 is not None and (nuevo or camb):
                txt = impacto(r, r2)
                if txt:
                    estado += "<br>" + txt
            st.markdown(f'<div class="em-ed-estado">{estado}</div>', unsafe_allow_html=True)
            st.button("Aplicar cambios", key=f"{k}_aplicar_{tipo}", on_click=cb_aplicar, args=(k, tipo),
                      type="primary", icon=":material/check:", width="stretch",
                      disabled=not valido or not (nuevo or camb))
            st.button("Descartar cambios" if (nuevo or camb) else "Cerrar el editor", key=f"{k}_cerrar_{tipo}",
                      on_click=cb_cerrar, args=(k, tipo), type="tertiary",
                      icon=":material/undo:" if (nuevo or camb) else ":material/close:")
        with der:
            if tipo == "e":
                re2 = resultados_por_id(E2, r2).get(b["id"]) if r2 is not None else None
                panel_empresa(e, re2, r2 if r2 is not None else r, E["plazo"], col, f"{k}_costes_emp")
            else:
                for p in g.problemas():
                    st.error(p[0].upper() + p[1:] + ".")
                if valido:
                    rr = r2 if r2 is not None else r
                    m1, m2, m3 = st.columns(3)
                    m1.metric("Precio de reserva", es(g.precio_reserva) + " €" if math.isfinite(g.precio_reserva)
                              else "sin límite", help="Precio a partir del cual el grupo deja de comprar.")
                    m2.metric("Compra cada uno", es(float(g.q(rr.p_c))))
                    m3.metric("Compra el grupo", es(float(g.Q(rr.p_c))))
                    st.plotly_chart(graficas.demanda_grupo(g, rr.p_c, col), config=graficas.CONFIG,
                                    key=f"{k}_demanda_grupo")


def formulas_empresa(e: Empresa) -> dict[str, str]:
    a, b, CF = tex(e.a), tex(e.b), tex(e.CF)
    if e.forma == "cuadratica":
        cv, cmg, cvme = fr"{a}\,q + {co(e.b)}\,q^{{2}}", fr"{a} + {co(2 * e.b)}\,q", fr"{a} + {co(e.b)}\,q"
        of = fr"q(p) = \frac{{p - {a}}}{{{tex(2 * e.b)}}}"
    elif e.forma == "cubica":
        cv = fr"{a}\,q - {co(e.b)}\,q^{{2}} + {co(e.c)}\,q^{{3}}"
        cmg = fr"{a} - {co(2 * e.b)}\,q + {co(3 * e.c)}\,q^{{2}}"
        cvme = fr"{a} - {co(e.b)}\,q + {co(e.c)}\,q^{{2}}"
        of = fr"q(p) = \frac{{{b} + \sqrt{{{tex(e.b ** 2)} - {tex(3 * e.c)}\,({a} - p)}}}}{{{tex(3 * e.c)}}}"
    elif e.forma == "potencial":
        cv, cmg, cvme = fr"{a}\,q^{{{b}}}", fr"{tex(e.a * e.b)}\,q^{{{tex(e.b - 1)}}}", fr"{a}\,q^{{{tex(e.b - 1)}}}"
        of = fr"q(p) = \left(\frac{{p}}{{{tex(e.a * e.b)}}}\right)^{{{tex(1 / (e.b - 1))}}}"
    elif e.forma == "exponencial":
        cv, cmg = fr"{tex(e.a / e.b)}\left(e^{{{b}\,q}} - 1\right)", fr"{a}\,e^{{{b}\,q}}"
        cvme = fr"\frac{{{tex(e.a / e.b)}\left(e^{{{b}\,q}} - 1\right)}}{{q}}"
        of = fr"q(p) = \frac{{\ln(p / {a})}}{{{b}}}"
    else:
        cv, cmg, cvme = fr"{a}\,q", a, a
        of = fr"q(p) = {tex(e.cap)}\ (\text{{capacidad}})"
    return {"C": fr"C(q) = {CF} + {cv}", "CMg": fr"CMg(q) = {cmg}", "CVMe": fr"CVMe(q) = {cvme}",
            "CMe": fr"CMe(q) = {cvme} + \frac{{{CF}}}{{q}}", "oferta": of}


def resultados_por_id(E: dict, r) -> dict:
    """Resultado de cada empresa en el equilibrio, por su id (las de datos no válidos no están en el mercado)."""
    validas_id = [d["id"] for d in E["empresas"] if empresa(d).valida()]
    return dict(zip(validas_id, r.empresas)) if len(validas_id) == len(r.empresas) else {}


def panel_empresa(e: Empresa, re, r, plazo: str, col: str, clave_graf: str, compacto: bool = False) -> None:
    """Fórmulas, precio de cierre, umbral de rentabilidad, función de oferta y gráfica de costes de una empresa.
    Lo usan la ficha (con el editor al lado) y cada expediente (compacto)."""
    for p in e.problemas():
        (st.warning if "se usa" in p else st.error)(p[0].upper() + p[1:] + ".")
    if not e.valida():
        return
    f = formulas_empresa(e)
    st.latex(f["C"] + r"\qquad " + f["CMg"])
    st.latex(f["CVMe"] + r"\qquad " + f["CMe"])
    qc, pc = e.minimo_CVMe()
    qr, pr = e.minimo_CMe()
    ayuda_c, ayuda_r = f"Mínimo del CVMe; se alcanza en q = {es(qc)}.", f"Mínimo del CMe; se alcanza en q = {es(qr)}."
    if compacto:
        celdas = [("Precio de cierre", es(pc) + " €", ayuda_c), ("Umbral de rentabilidad", es(pr) + " €", ayuda_r)]
        if re:
            celdas += [("Producción (cada una)", es(re.q), "Unidades que produce cada empresa de este tipo."),
                       ("Beneficio (cada una)", es(re.beneficio) + " €", "Ingreso menos coste variable y coste fijo.",
                        "baja" if re.beneficio < -1e-9 else "")]
        st.markdown(estilo.metricas(celdas), unsafe_allow_html=True)
    else:
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Precio de cierre", es(pc) + " €", help=ayuda_c)
        m2.metric("Umbral de rentabilidad", es(pr) + " €", help=ayuda_r)
        if re:
            m3.metric("Producción (cada una)", es(re.q))
            m4.metric("Beneficio (cada una)", es(re.beneficio) + " €")
    tope = r"\ \ (\le " + tex(e.cap) + ")" if math.isfinite(e.cap) and e.forma != "constante" else ""
    st.latex(r"\text{Oferta: } " + f["oferta"] + tope + r"\quad\text{si } p \ge "
             + tex(round(pc if plazo == "corto" else pr, 4)) + r",\ \text{si no } 0")
    st.plotly_chart(graficas.costes_empresa(e, plazo, r.p_s, re.q if re else None, col, alto=320 if compacto else 380),
                    config=graficas.CONFIG, key=clave_graf)
    if re:
        baja = ' class="baja"' if re.beneficio < -1e-9 else ""
        texto = (("" if e.n == 1 else "Cada una: ") + f"ingreso <b>{es(re.ingreso)}</b> − CV <b>{es(re.CV)}</b> − CF "
                 f"<b>{es(re.CF_pagado)}</b>" + (" (irrecuperable)" if plazo == "corto" else "")
                 + f" = beneficio <b{baja}>{es(re.beneficio)} €</b>")
        if compacto and re.activa and r.X_prod > 0:
            texto += f" · {es(100 * e.n * re.q / r.X_prod, 1)} % del mercado" + (
                f" ({es(e.n * re.q)} u entre las {e.n})" if e.n > 1 else "")
        st.markdown(f'<div class="em-cuenta">{texto}</div>', unsafe_allow_html=True)


def pestana_empresas(k: str, E: dict, r, plazo: str, s: int) -> None:
    datos = E["empresas"]
    tabla_empresas(k, E, r)
    st.markdown('<div style="height:.6rem"></div>', unsafe_allow_html=True)
    editor(k, "e", E, r, s)
    validas = [(empresa(x), color(i)) for i, x in enumerate(datos) if empresa(x).valida()]
    if validas:
        with st.expander("Comparativa de costes de todas las empresas (una de cada tipo)",
                         icon=":material/stacked_line_chart:"):
            st.plotly_chart(graficas.costes_comparados([v[0] for v in validas], r.p_s, [v[1] for v in validas]),
                            config=graficas.CONFIG, key=f"{k}_costes_cmp")


ORDEN_EXP = {"tabla": "Orden de la tabla", "umbral": "Umbral de rentabilidad", "beneficio": "Beneficio"}


def estado_empresa(re) -> tuple[str, str]:
    """Texto y tono del sello de un expediente."""
    if re is None:
        return "Datos no válidos", "gris"
    if not re.activa:
        return "Cerrada", "rojo"
    if re.beneficio < -1e-9:
        return "Produce con pérdidas", "ambar"
    return "En producción", "verde"


def expediente(k: str, d: dict, i: int, re, r, plazo: str, retraso: float) -> None:
    e = empresa(d)
    estampa, tono = estado_empresa(re)
    curva = FORMAS_COSTE[e.forma]["nombre"] if e.forma in FORMAS_COSTE else e.forma
    sub = (f"<b>{e.n}</b> " + ("empresa" if e.n == 1 else "empresas idénticas") + f" · {escape(curva)} · "
           f"coste fijo <b>{es(e.CF)} €</b> · "
           + (f"capacidad <b>{es(e.capacidad, 1)}</b>" if e.capacidad > 0 else "sin límite de capacidad"))
    with st.container(key=f"expediente_{k}_{d['id']}"):
        st.markdown(estilo.cabecera_expediente(i + 1, e.nombre, color(i), sub, estampa, tono, retraso),
                    unsafe_allow_html=True)
        panel_empresa(e, re, r, plazo, color(i), f"{k}_exp_{d['id']}", compacto=True)
        st.button("Editar", key=f"{k}_editar_{d['id']}", on_click=cb_editar, args=(k, d["id"]),
                  icon=":material/edit:", type="tertiary")


def pestana_expedientes(k: str, E: dict, r, plazo: str) -> None:
    datos = E["empresas"]
    res = resultados_por_id(E, r)
    c1, c2 = st.columns([2.3, 1.4], vertical_alignment="center")
    c1.markdown('<div class="em-nota">Un expediente por tipo de empresa. <b>Produce con pérdidas</b>: cubre el coste '
                'variable medio, pero no el coste medio.</div>', unsafe_allow_html=True)
    with c2, st.container(horizontal=True, horizontal_alignment="right", vertical_alignment="center", gap="small"):
        st.markdown('<div class="em-eti">Ordenar por</div>', unsafe_allow_html=True, width="content")
        orden = st.segmented_control("Ordenar por", list(ORDEN_EXP), key=f"{k}_orden_exp", default="tabla",
                                     format_func=ORDEN_EXP.get, label_visibility="collapsed") or "tabla"
    items = list(enumerate(datos))
    if orden == "umbral":
        items.sort(key=lambda t: empresa(t[1]).minimo_CMe()[1] if empresa(t[1]).valida() else math.inf)
    elif orden == "beneficio":
        items.sort(key=lambda t: -res[t[1]["id"]].beneficio if t[1]["id"] in res else math.inf)
    for fila in range(0, len(items), 2):
        cols = st.columns(2, gap="large")
        for j, (col_st, (i, d)) in enumerate(zip(cols, items[fila:fila + 2])):
            with col_st:
                expediente(k, d, i, res.get(d["id"]), r, plazo, retraso=0.25 + 0.15 * (fila + j))


def pestana_consumidores(k: str, E: dict, r, s: int) -> None:
    tabla_grupos(k, E, r)
    if r.escasez > 1e-9:
        st.caption("Con escasez, «Compra» = lo que querrían comprar al precio máximo; sólo se atiende una parte.")
    st.markdown('<div style="height:.6rem"></div>', unsafe_allow_html=True)
    editor(k, "g", E, r, s)


# =============================================================================
# Vistas
# =============================================================================
def nota_metodologica() -> None:
    """Las explicaciones largas, fuera de la vista principal: sólo para quien las abra."""
    with st.expander("Nota metodológica", icon=":material/menu_book:"):
        c1, c2, c3 = st.columns(3, gap="large")
        c1.markdown(
            "**Mercado**\n\n"
            "- Demanda agregada: suma horizontal de los grupos de consumidores. Oferta agregada: la de todas las "
            "empresas, cada tipo por su número de copias.\n"
            "- **Corto plazo**: el coste fijo ya está pagado; una empresa produce si el precio cubre su CVMe mínimo "
            "(precio de cierre).\n"
            "- **Largo plazo**: el coste fijo es evitable; produce si el precio cubre su CMe mínimo (umbral de "
            "rentabilidad).\n"
            "- Una empresa o un grupo nuevos usan los valores que muestran en gris mientras no se escriban otros.")
        c2.markdown(
            "**Medidas**\n\n"
            "- Se aplican en el orden de la cadena de medidas; cada paso acumula los anteriores. Una medida que no se "
            "puede aplicar se salta y se avisa.\n"
            "- Impuestos y subvenciones: por unidad o ad valorem (% sobre el precio que recibe el productor).\n"
            "- Precio máximo con escasez: racionamiento eficiente (compran los consumidores que más valoran el bien).\n"
            "- Precio mínimo con compra pública: lo que compra el Estado no se consume y se valora en 0.")
        c3.markdown(
            "**Indicadores y figuras**\n\n"
            "- Excedente total = consumidor + productor + saldo del Estado. Pérdida de bienestar = excedente total "
            "sin medidas − el del paso en pantalla.\n"
            "- «Diferencias frente a» elige la referencia de las cifras, las flechas y la cascada.\n"
            "- Escalera: un bloque por tipo de empresa (ancho = lo que producen todas sus copias, alto = coste "
            "medio); entre el bloque y el precio, el beneficio o la pérdida. Las que no producen, a la altura del "
            "precio que necesitarían.\n"
            "- Expedientes: «produce con pérdidas» = cubre el coste variable pero no el fijo.")


AYUDA = {
    "dem": "Suma horizontal de la demanda de cada grupo. El punto es lo que se compra; con un impuesto o una "
           "subvención se rotula lo que paga el consumidor. «Por grupo» añade la curva de cada grupo.",
    "eq": "EC: excedente del consumidor · EP: excedente del productor · en lacre, la pérdida irrecuperable. Con una "
          "medida, el punto hueco es el equilibrio sin medidas. Pasa el ratón por un área para ver su valor.",
    "ofe": "Suma horizontal de la oferta de cada tipo de empresa (por su número de copias). El punto es lo que se "
           "produce. «Por empresa» añade la curva de cada tipo.",
    "esc": "Un bloque por tipo de empresa: ancho = lo que producen todas sus copias, alto = coste medio. Rayado "
           "claro: beneficio; lacre: pérdida. Las que no producen, rayadas en lacre a la altura del precio que "
           "necesitarían.",
    "cas": "Del excedente total de la referencia al de la situación en pantalla: cambio del consumidor, del "
           "productor y del saldo del Estado. El hueco final es la pérdida (o la ganancia) de bienestar.",
}


def vista_escenario(k: str) -> None:
    E = ss.escenarios[k]
    m, pasos = calc[k]
    s = paso_visto(E, pasos)
    r, iv = pasos[s]["r"], pasos[s]["iv"]
    base, nombre_base = base_de(pasos, s)
    ce, cg = colores_validos(E)

    linea_medidas(k, E, pasos, s)
    st.markdown(kpis(r, base, nombre_base, not E["medidas"]), unsafe_allow_html=True)
    alertas = []
    if r.escasez > 1e-9:
        alertas.append(f"Escasez: faltan <b>{es(r.escasez)}</b> unidades al precio regulado.")
    if r.excedente_oferta > 1e-9:
        alertas.append(f"Excedente de oferta: sobran <b>{es(r.excedente_oferta)}</b> unidades.")
    alertas += list(r.avisos)
    if alertas:
        st.markdown('<div class="em-alertas">' + "<br>".join("▲ " + a for a in alertas) + "</div>",
                    unsafe_allow_html=True)

    st.markdown('<div style="height:1rem"></div>', unsafe_allow_html=True)
    base_flecha = base if (abs(base.X - r.X) + abs(base.p_c - r.p_c) + abs(base.X_prod - r.X_prod)) > 1e-9 else None
    f1 = st.columns([1, 1.3, 1], gap="large")
    with f1[0]:
        cont, _ = tarjeta(f"{k}_dem", "Demanda agregada", 1, ayuda=AYUDA["dem"])
        with cont:
            st.plotly_chart(graficas.demanda_agregada(m, r, base_flecha, cg, desglose=bool(ss.get(f"desglose_{k}_dem"))),
                            config=graficas.CONFIG, key=f"{k}_g_dem")
            desglose(f"{k}_dem", "Por grupo", [(c, g.nombre) for c, g in zip(cg, m.grupos)])
    with f1[1]:
        cont, _ = tarjeta(f"{k}_eq", "Equilibrio y excedentes", 2, ayuda=AYUDA["eq"])
        with cont:
            st.plotly_chart(graficas.equilibrio(m, r, iv, eje_y=False), config=graficas.CONFIG, key=f"{k}_g_eq")
    with f1[2]:
        cont, _ = tarjeta(f"{k}_ofe", "Oferta agregada", 3, ayuda=AYUDA["ofe"])
        with cont:
            st.plotly_chart(graficas.oferta_agregada(m, r, base_flecha, ce, desglose=bool(ss.get(f"desglose_{k}_ofe")),
                                                     eje_y=False), config=graficas.CONFIG, key=f"{k}_g_ofe")
            desglose(f"{k}_ofe", "Por empresa", [(c, e.nombre + (f" (×{e.n})" if e.n > 1 else ""))
                                                 for c, e in zip(ce, m.empresas)])
    st.markdown('<div style="height:1.4rem"></div>', unsafe_allow_html=True)
    f2 = st.columns([1.3, 1], gap="large")
    total = sum(e.n for e in m.empresas)
    with f2[0]:
        cont, _ = tarjeta(f"{k}_esc", "Escalera de costes", 4, detalle=f"{r.activas} de {total} empresas producen",
                          ayuda=AYUDA["esc"])
        with cont:
            st.plotly_chart(graficas.escalera(r, E["plazo"], ce), config=graficas.CONFIG, key=f"{k}_g_esc")
    with f2[1]:
        nombre_r = "Paso " + str(s) if s else "Libre"
        nombre_r = nombre_r if nombre_r != nombre_base else "Ahora"
        cambia = any(abs(a - b) > 1e-9 * max(1.0, abs(base.ET))
                     for a, b in ((r.EC, base.EC), (r.EP, base.EP), (r.saldo_estado, base.saldo_estado)))
        cont, _ = tarjeta(f"{k}_cas", "Cascada de bienestar", 5,
                          detalle=f"de «{nombre_base}» a «{nombre_r}»" if cambia else "", ayuda=AYUDA["cas"])
        with cont:
            if cambia:
                st.plotly_chart(graficas.cascada(base, r, nombre_base, nombre_r), config=graficas.CONFIG,
                                key=f"{k}_g_cas")
            elif not E["medidas"]:
                st.markdown(estilo.vacio(f"Sin medidas, el excedente total es el del mercado libre: "
                                         f"<b>{es(r.ET)} €</b>.<br>Añade una medida para ver quién gana y quién "
                                         "pierde.", 330), unsafe_allow_html=True)
            else:
                st.markdown(estilo.vacio(f"El bienestar no cambia frente a «{escape(nombre_base)}»: "
                                         f"<b>{es(r.ET)} €</b>.", 330), unsafe_allow_html=True)

    st.markdown('<div style="height:1.2rem"></div>', unsafe_allow_html=True)
    nota_metodologica()
    st.markdown('<div style="height:1rem"></div>', unsafe_allow_html=True)
    etiquetas = etiquetas_pestanas(E)
    clave_t = f"{k}_pestanas"
    if ss.get(clave_t) not in etiquetas.values():  # primera vez, o ha cambiado el número de empresas o grupos
        ss[clave_t] = etiquetas[ss.get(f"{k}_pestana", "e")]
    # las tres pestañas se dibujan siempre: al cambiar de una a otra el contenido ya está y la página no salta
    pestanas = st.tabs(list(etiquetas.values()), key=clave_t, on_change="rerun")
    for tipo, t in zip(etiquetas, pestanas):
        if t.open:
            ss[f"{k}_pestana"] = tipo
        with t:
            if tipo == "e":
                pestana_empresas(k, E, r, E["plazo"], s)
            elif tipo == "x":
                pestana_expedientes(k, E, r, E["plazo"])
            else:
                pestana_consumidores(k, E, r, s)


def vista_comparar() -> None:
    (mA, pA), (mB, pB) = calc["A"], calc["B"]
    sA, sB = paso_visto(ss.escenarios["A"], pA), paso_visto(ss.escenarios["B"], pB)
    rA, rB = pA[sA]["r"], pB[sB]["r"]
    st.markdown(f'<div class="em-nota" style="margin:.6rem 0 .4rem">Cada escenario, en el paso que tenga seleccionado: '
                f'<b>A</b>, paso {sA} ({NOMBRE_PLAZO[ss.escenarios["A"]["plazo"]].lower()}) · <b>B</b>, paso {sB} '
                f'({NOMBRE_PLAZO[ss.escenarios["B"]["plazo"]].lower()}).</div>', unsafe_allow_html=True)
    izq, der = st.columns([1, 1.25], gap="large")
    with izq:
        cont, _ = tarjeta("cmp_tabla", "Indicadores")
        with cont:
            filas = []
            for fa, fb, bueno in zip(filas_indicadores(rA, rA, "A"), filas_indicadores(rB, rB, "B"),
                                     (None, None, None, None, True, True, True, True, True)):
                d = fb["Valor"] - fa["Valor"]
                clase = "" if bueno is None or abs(d) < 1e-9 else ("sube" if d > 0 else "baja")
                filas.append(f'<tr><td>{fa["Indicador"]}</td><td>{es(fa["Valor"])}</td><td>{es(fb["Valor"])}</td>'
                             f'<td class="{clase}">{es_signo(d) if abs(d) >= 1e-9 else ""}</td></tr>')
            filas.append(f'<tr><td>Pérdida frente al mercado libre (€)</td><td>{es(rA.perdida)}</td>'
                         f'<td>{es(rB.perdida)}</td><td>{es_signo(rB.perdida - rA.perdida)}</td></tr>')
            filas.append(f'<tr><td>Empresas que producen</td><td>{rA.activas}</td><td>{rB.activas}</td>'
                         f'<td>{rB.activas - rA.activas:+d}</td></tr>')
            st.markdown('<table class="em-cmp"><tr><th>Indicador</th><th>A</th><th>B</th><th>B − A</th></tr>'
                        + "".join(filas) + "</table>", unsafe_allow_html=True)
            with st.container(horizontal=True, gap="small"):
                st.button("Copiar A en B", on_click=cb_copiar_escenario, args=("A", "B"), icon=":material/east:",
                          type="tertiary", help="B pasa a ser una copia exacta de A.")
                st.button("Copiar B en A", on_click=cb_copiar_escenario, args=("B", "A"), icon=":material/west:",
                          type="tertiary", help="A pasa a ser una copia exacta de B.")
    with der:
        cont, _ = tarjeta("cmp_eq", "Equilibrios de A y B", 1, ayuda="A en trazo continuo, B en discontinuo.")
        with cont:
            st.plotly_chart(graficas.comparar_equilibrios(mA, rA, mB, rB), config=graficas.CONFIG, key="g_cmp_eq")
    st.markdown('<div style="height:1.2rem"></div>', unsafe_allow_html=True)
    c1, c2, c3 = st.columns([1, 1, 1], gap="large")
    with c1:
        cont, _ = tarjeta("cmp_cas", "Cascada de bienestar de A a B", 2, ayuda=AYUDA["cas"])
        with cont:
            st.plotly_chart(graficas.cascada(rA, rB, "A", "B"), config=graficas.CONFIG, key="g_cmp_cas")
    for col, k_, r_ in ((c2, "A", rA), (c3, "B", rB)):
        with col:
            cont, _ = tarjeta(f"cmp_esc_{k_}", f"Escalera de costes · {k_}", 3 if k_ == "A" else 4, ayuda=AYUDA["esc"])
            with cont:
                st.plotly_chart(graficas.escalera(r_, ss.escenarios[k_]["plazo"], colores_validos(ss.escenarios[k_])[0]),
                                config=graficas.CONFIG, key=f"g_cmp_esc_{k_}")


if vista in ("A", "B"):
    vista_escenario(vista)
else:
    vista_comparar()
if "_aviso_flotante" in ss:  # lo que acaba de hacer el editor (aplicar, eliminar)
    st.toast(ss.pop("_aviso_flotante"), icon=":material/check_circle:")
st.markdown(estilo.pie(datetime.now().strftime("%d/%m/%Y a las %H:%M")), unsafe_allow_html=True)
