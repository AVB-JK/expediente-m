"""Tema de Streamlit por visitante.

Streamlit guarda las opciones [theme] para todo el servidor, pero se las manda a cada navegador en un mensaje propio,
al empezar cada ejecución. Aquí se completa ese mensaje con el tema elegido en la sesión (`st.session_state.tema`), de
modo que dos personas pueden usar la aplicación a la vez, una en oscuro y otra en claro. Las tipografías y los radios
son iguales en los dos temas y siguen saliendo de config.toml.

Se apoya en una función interna de Streamlit (por eso requirements.txt de la versión publicada fija la versión exacta);
si una versión futura la cambia, los controles se quedan en el tema de partida y lo avisa tests/test_tema.py.
"""
from __future__ import annotations

from functools import wraps

from streamlit.runtime.app_session import AppSession
from streamlit.string_util import to_snake_case

from .estilo import TEMAS, Tema

METODO = "_create_new_session_message"


def poner_tema(msg, t: Tema) -> None:
    """Escribe en el mensaje de tema (CustomThemeConfig) las opciones del tema t."""
    for opcion, valor in t.config.items():
        campo = to_snake_case(opcion)
        if opcion == "base":
            msg.base = msg.BaseTheme.DARK if valor == "dark" else msg.BaseTheme.LIGHT
        elif isinstance(valor, list):
            del getattr(msg, campo)[:]
            getattr(msg, campo).extend(valor)
        else:
            setattr(msg, campo, valor)


def con_tema_de_sesion(crear_mensaje):
    @wraps(crear_mensaje)
    def crear(sesion, *args, **kwargs):
        msg = crear_mensaje(sesion, *args, **kwargs)
        try:
            t = TEMAS[sesion.session_state["tema"]]
        except KeyError:  # la sesión acaba de empezar: todavía no ha elegido tema
            return msg
        poner_tema(msg.new_session.custom_theme, t)
        return msg

    crear.tema_de_sesion = True
    return crear


def instalar() -> bool:
    """Activa el tema por sesión (una vez por servidor). False si esta versión de Streamlit no lo permite."""
    actual = getattr(AppSession, METODO, None)
    if actual is None:
        return False
    if not getattr(actual, "tema_de_sesion", False):
        setattr(AppSession, METODO, con_tema_de_sesion(actual))
    return True
