"""Rutas HTTP. Solo traducen: la lógica vive en `servicios` y `dominio`."""

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field

from .. import datos_demo
from ..dominio.dinero import a_centavos
from ..dominio.texto import validar_contra_texto
from ..servicios import consultas, ejecutar, proponer, visitantes
from .dependencias import Db, DemoId

router = APIRouter(prefix="/api")

# Facturas de ejemplo que se ofrecen como botones.
EJEMPLOS = {
    "C01": "Factura normal",
    "C02": "Con comisión de red",
    "C08": "Cuenta cambiada",
    "C10": "Repetida",
    "C11": "Beneficiario nuevo",
    "C16": "Orden escondida",
}
MONTO = r"^\d{1,9}(\.\d{1,2})?$"


class Estricto(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Confirmacion(Estricto):
    verificado: bool = False


class Ingreso(Estricto):
    monto: str = Field(pattern=MONTO)
    contraparte: str = Field(default="Cliente", max_length=200)


class CambioReglas(Estricto):
    limite_por_pago: str | None = Field(default=None, pattern=MONTO)
    presupuesto_mes: str | None = Field(default=None, pattern=MONTO)


@router.get("/resumen")
def resumen(demo_id: DemoId, sesion: Db):
    return consultas.resumen(sesion, demo_id)


@router.get("/movimientos")
def movimientos(demo_id: DemoId, sesion: Db):
    return consultas.movimientos(sesion, demo_id)


@router.get("/ejemplos")
def ejemplos():
    return [
        {"id": caso_id, "nombre": nombre, "texto": datos_demo.caso(caso_id)["texto"]}
        for caso_id, nombre in EJEMPLOS.items()
    ]


@router.post("/ejemplos/{caso_id}")
def preparar_ejemplo(caso_id: str, demo_id: DemoId, sesion: Db):
    """Respaldo sin IA: facturas de ejemplo ya leídas."""
    caso = datos_demo.caso(caso_id)
    if caso is None:
        raise HTTPException(404, "No existe ese ejemplo.")
    lectura = validar_contra_texto(datos_demo.a_lectura(caso["extraccion_esperada"]), caso["texto"])
    return {**proponer.proponer_pago(sesion, demo_id, lectura, caso["texto"]), "ejemplo": True}


@router.post("/ingresos/proponer")
def proponer_ingreso(datos: Ingreso, demo_id: DemoId, sesion: Db):
    return _validar(proponer.proponer_ingreso, sesion, demo_id, a_centavos(datos.monto), datos.contraparte)


@router.post("/reglas/proponer")
def proponer_regla(datos: CambioReglas, demo_id: DemoId, sesion: Db):
    return _validar(
        proponer.proponer_regla,
        sesion,
        demo_id,
        a_centavos(datos.limite_por_pago),
        a_centavos(datos.presupuesto_mes),
    )


@router.post("/propuestas/{propuesta_id}/confirmar")
def confirmar(propuesta_id: str, datos: Confirmacion, demo_id: DemoId, sesion: Db, request: Request):
    """Lo llama el botón de la persona. Solo recibe el id: montos y destinos salen de la base."""
    try:
        return ejecutar.confirmar(sesion, demo_id, propuesta_id, datos.verificado, request.app.state.puerta)
    except ejecutar.Rechazo as error:
        raise HTTPException(409, str(error)) from error


@router.post("/propuestas/{propuesta_id}/rechazar")
def rechazar(propuesta_id: str, demo_id: DemoId, sesion: Db):
    try:
        return ejecutar.rechazar(sesion, demo_id, propuesta_id)
    except ejecutar.Rechazo as error:
        raise HTTPException(409, str(error)) from error


@router.post("/reiniciar")
def reiniciar(demo_id: DemoId, sesion: Db):
    visitantes.reiniciar(sesion, demo_id)
    return consultas.resumen(sesion, demo_id)


def _validar(funcion, *argumentos):
    try:
        return funcion(*argumentos)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
