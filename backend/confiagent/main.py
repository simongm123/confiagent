"""Arma la aplicación: API y, si ya está construido, el frontend."""

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from . import config
from .api.rutas import router
from .db.sesion import crear_fabrica
from .pagos.simulador import Simulador


def crear_app(url_base_datos: str | None = None) -> FastAPI:
    app = FastAPI(title="ConfiAgent", docs_url=None, redoc_url=None)
    app.state.fabrica = crear_fabrica(url_base_datos or config.DATABASE_URL)
    app.state.puerta = Simulador()  # la demo solo simula pagos
    app.include_router(router)
    if config.FRONTEND_DIST.is_dir():
        app.mount("/", StaticFiles(directory=config.FRONTEND_DIST, html=True), name="frontend")
    return app
