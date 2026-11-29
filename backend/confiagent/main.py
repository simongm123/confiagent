"""Arma la aplicación: API, agentes y, si ya está construido, el frontend."""

import os

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from . import config
from .agentes.orquestador import Conversacion
from .api.rutas import router
from .db.sesion import crear_fabrica
from .fuentes.belo_precios import PreciosBelo
from .fuentes.belo_saldo import SaldoSimulado
from .pagos.simulador import Simulador


def crear_app(
    url_base_datos: str | None = None, modelo=None, precios=None, fuente_saldo=None
) -> FastAPI:
    app = FastAPI(title="ConfiAgent", docs_url=None, redoc_url=None, openapi_url=None)
    app.state.fabrica = crear_fabrica(url_base_datos or config.DATABASE_URL)
    app.state.puerta = Simulador()  # la demo solo simula pagos
    app.state.precios = (
        precios
        if precios is not None
        else PreciosBelo(url=config.BELO_PRECIOS_URL, activo=config.BELO_PRECIOS_ACTIVO)
    )
    app.state.fuente_saldo = fuente_saldo if fuente_saldo is not None else SaldoSimulado()

    # Sin clave (o con el interruptor apagado) la demo funciona con los ejemplos ya leídos.
    if modelo is None and config.IA_ACTIVA and os.getenv("GOOGLE_API_KEY"):
        modelo = config.MODELO
    app.state.conversacion = Conversacion(app.state.fabrica, modelo) if modelo else None

    app.include_router(router)
    if config.FRONTEND_DIST.is_dir():
        app.mount("/", StaticFiles(directory=config.FRONTEND_DIST, html=True), name="frontend")
    return app
