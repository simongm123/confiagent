"""Sesión de base de datos y visitante (cookie firmada, sin login)."""

import hashlib
import hmac
from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, Request, Response
from sqlalchemy.orm import Session

from .. import config
from ..servicios import visitantes

COOKIE = "confiagent_demo"


def _firma(demo_id: str) -> str:
    return hmac.new(config.SECRETO_COOKIE.encode(), demo_id.encode(), hashlib.sha256).hexdigest()


def sesion_db(request: Request) -> Iterator[Session]:
    with request.app.state.fabrica() as sesion:
        yield sesion


Db = Annotated[Session, Depends(sesion_db)]


def demo_actual(request: Request, response: Response, sesion: Db) -> str:
    """El id del visitante sale siempre de la cookie firmada, nunca de lo que mande el cliente."""
    demo_id, _, firma = request.cookies.get(COOKIE, "").partition(".")
    if demo_id and hmac.compare_digest(firma, _firma(demo_id)) and visitantes.existe(sesion, demo_id):
        sesion.rollback()  # cierra la lectura antes de que la ruta escriba
        return demo_id

    demo_id = visitantes.crear_demo(sesion)
    response.set_cookie(
        COOKIE,
        f"{demo_id}.{_firma(demo_id)}",
        max_age=7 * 24 * 3600,
        httponly=True,
        samesite="lax",
        secure=config.COOKIE_SEGURA,
    )
    return demo_id


DemoId = Annotated[str, Depends(demo_actual)]
