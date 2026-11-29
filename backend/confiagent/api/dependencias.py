"""Sesión de base de datos y visitante (cookie firmada, sin login)."""

import hashlib
import hmac
from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, Request, Response
from sqlalchemy.orm import Session

from .. import config, datos_demo
from ..servicios import visitantes

COOKIE = "confiagent_demo"


def _firma(demo_id: str) -> str:
    return hmac.new(config.SECRETO_COOKIE.encode(), demo_id.encode(), hashlib.sha256).hexdigest()


def sesion_db(request: Request) -> Iterator[Session]:
    with request.app.state.fabrica() as sesion:
        yield sesion


Db = Annotated[Session, Depends(sesion_db)]


def perfil_actual(request: Request) -> str:
    """La pestaña elegida. Si el perfil freelancer está apagado o es desconocido, usa agencia."""
    if not config.FREELANCER_ACTIVO:
        return datos_demo.AGENCIA
    perfil = request.headers.get("x-perfil", "")
    return perfil if perfil in datos_demo.PERFILES else datos_demo.AGENCIA


Perfil = Annotated[str, Depends(perfil_actual)]


def demo_actual(request: Request, response: Response, sesion: Db, perfil: Perfil) -> str:
    """El id del visitante sale siempre de la cookie firmada, nunca de lo que mande el cliente."""
    cookie = COOKIE if perfil == datos_demo.AGENCIA else f"{COOKIE}_{perfil}"
    demo_id, _, firma = request.cookies.get(cookie, "").partition(".")
    if demo_id and hmac.compare_digest(firma, _firma(demo_id)) and visitantes.existe(sesion, demo_id):
        sesion.rollback()  # cierra la lectura antes de que la ruta escriba
        return demo_id

    demo_id = visitantes.crear_demo(sesion, perfil)
    response.set_cookie(
        cookie,
        f"{demo_id}.{_firma(demo_id)}",
        max_age=7 * 24 * 3600,
        httponly=True,
        samesite="lax",
        secure=config.COOKIE_SEGURA,
    )
    return demo_id


DemoId = Annotated[str, Depends(demo_actual)]
