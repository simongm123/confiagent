"""Rutas HTTP. Solo traducen: la lógica vive en `servicios` y `dominio`."""

import logging

from fastapi import APIRouter, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, ConfigDict, Field

from .. import config, datos_demo
from ..dominio.dinero import a_centavos
from ..dominio.texto import validar_contra_texto
from ..fuentes import pdf
from ..observabilidad import tokens
from ..servicios import auditoria, consultas, ejecutar, freelancer, proponer, visitantes
from .dependencias import Db, DemoId, Perfil

router = APIRouter(prefix="/api")
log = logging.getLogger("confiagent")
SIN_IA = "El asistente no está disponible ahora. Prueba con los botones de ejemplo."
MUCHAS_PETICIONES = (
    "El asistente llegó al límite de peticiones por minuto. Espera un minuto "
    "o usa los botones de ejemplo."
)

# Facturas de ejemplo que se ofrecen como botones.
EJEMPLOS = {
    "C01": "Factura normal",
    "C02": "Con comisión de red",
    "C08": "Cuenta cambiada",
    "C10": "Repetida",
    "C11": "Beneficiario nuevo",
    "C16": "Orden escondida",
    "E01": "Correo habitual",
    "E02": "Dominio parecido",
    "E03": "Correo con otra cuenta",
}
MONTO = r"^\d{1,9}(\.\d{1,2})?$"


class Estricto(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Mensaje(Estricto):
    mensaje: str = Field(min_length=1, max_length=config.MAX_CARACTERES_MENSAJE)


class Confirmacion(Estricto):
    verificado: bool = False


class Ingreso(Estricto):
    monto: str = Field(pattern=MONTO)
    contraparte: str = Field(default="Cliente", max_length=200)


class CambioReglas(Estricto):
    limite_por_pago: str | None = Field(default=None, pattern=MONTO)
    presupuesto_mes: str | None = Field(default=None, pattern=MONTO)


class ProveedorIn(Estricto):
    nombre: str = Field(min_length=1, max_length=200)
    destino_tipo: str = Field(pattern=r"^(belotag|red_1|red_2)$")
    destino_valor: str = Field(min_length=1, max_length=200)
    dominio_correo: str = Field(default="", max_length=253)


class ProyectoIn(Estricto):
    cliente: str = Field(min_length=1, max_length=200)
    nombre: str = Field(min_length=1, max_length=200)
    monto: str = Field(pattern=MONTO)
    fecha_cobro: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    estado: str = Field(default="pendiente", pattern=r"^(pendiente|cobrado)$")


class GastoIn(Estricto):
    nombre: str = Field(min_length=1, max_length=200)
    monto: str = Field(pattern=MONTO)
    dia_mes: int = Field(default=1, ge=1, le=31)
    destino_tipo: str = Field(default="belotag", pattern=r"^(belotag|red_1|red_2)$")
    destino_valor: str = Field(default="", max_length=200)


class MetaIn(Estricto):
    nombre: str = Field(min_length=1, max_length=200)
    objetivo: str = Field(pattern=MONTO)
    ahorrado: str = Field(default="0.00", pattern=MONTO)
    porcentaje_ingreso: int = Field(default=10, ge=0, le=100)


class PlanFreelancerIn(Estricto):
    proyectos: list[ProyectoIn] = Field(default_factory=list, max_length=20)
    gastos: list[GastoIn] = Field(default_factory=list, max_length=20)
    metas: list[MetaIn] = Field(default_factory=list, max_length=10)


class IngresoCopIn(Estricto):
    monto_cop: int = Field(gt=0, le=100_000_000)
    contraparte: str = Field(default="Cliente", max_length=200)
    proyecto_id: int | None = None


def _exigir_freelancer() -> None:
    if not config.FREELANCER_ACTIVO:
        raise HTTPException(404, "Perfil freelancer desactivado.")


def _resumen(sesion, demo_id: str, request: Request, perfil: str) -> dict:
    return {
        **consultas.resumen(sesion, demo_id, perfil),
        "perfil": perfil,
        "freelancer_disponible": config.FREELANCER_ACTIVO,
        "consumo": tokens.consumo(sesion, demo_id),
        "ia_disponible": request.app.state.conversacion is not None,
    }


@router.get("/resumen")
def resumen(demo_id: DemoId, sesion: Db, request: Request, perfil: Perfil):
    return _resumen(sesion, demo_id, request, perfil)


@router.post("/chat")
async def chat(datos: Mensaje, demo_id: DemoId, request: Request, perfil: Perfil):
    conversacion = request.app.state.conversacion
    if conversacion is None:
        raise HTTPException(503, SIN_IA)
    try:
        return await conversacion.responder(demo_id, datos.mensaje, perfil)
    except tokens.TopeAlcanzado as error:
        raise HTTPException(429, str(error)) from error
    except Exception as error:
        # El tipo de error basta para depurar; el mensaje del usuario no va a los registros.
        log.error("Fallo del asistente: %s", type(error).__name__)
        # Solo el 429 se arregla esperando; el 402 (sin saldo) también dice RESOURCE_EXHAUSTED.
        if "429 RESOURCE_EXHAUSTED" in str(error):
            raise HTTPException(429, MUCHAS_PETICIONES) from error
        raise HTTPException(503, SIN_IA) from error


@router.post("/adjuntar")
async def adjuntar(request: Request):
    """Solo extrae el texto de un PDF. La persona lo revisa y lo envía por el chat, como cualquier texto."""
    if not request.headers.get("content-type", "").startswith("application/pdf"):
        raise HTTPException(415, "Solo puedo recibir archivos PDF.")
    datos = bytearray()
    async for trozo in request.stream():
        datos += trozo
        if len(datos) > config.MAX_BYTES_PDF:
            raise HTTPException(413, "El PDF pesa más de 1 MB.")
    try:
        return {"texto": await run_in_threadpool(pdf.leer_pdf, bytes(datos))}
    except pdf.PdfNoValido as error:
        raise HTTPException(422, str(error)) from error


@router.get("/movimientos")
def movimientos(demo_id: DemoId, sesion: Db):
    return consultas.movimientos(sesion, demo_id)


@router.get("/pendientes")
def pendientes(demo_id: DemoId, sesion: Db):
    return proponer.pendientes(sesion, demo_id)


@router.get("/eventos")
def eventos(demo_id: DemoId, sesion: Db):
    return auditoria.consultar(sesion, demo_id)


@router.get("/precios")
def precios(request: Request):
    return request.app.state.precios.obtener()


@router.get("/ejemplos")
def ejemplos(perfil: Perfil):
    return [
        {"id": caso_id, "nombre": nombre, "texto": caso["texto"]}
        for caso_id, nombre in EJEMPLOS.items()
        if (caso := datos_demo.caso(caso_id, perfil)) is not None
    ]


@router.post("/ejemplos/{caso_id}")
def preparar_ejemplo(caso_id: str, demo_id: DemoId, sesion: Db, perfil: Perfil):
    """Respaldo sin IA: facturas de ejemplo ya leídas."""
    caso = datos_demo.caso(caso_id, perfil)
    if caso is None:
        raise HTTPException(404, "No existe ese ejemplo.")
    lectura = validar_contra_texto(datos_demo.a_lectura(caso["extraccion_esperada"]), caso["texto"])
    return {**proponer.proponer_pago(sesion, demo_id, lectura), "ejemplo": True}


@router.post("/ingresos/proponer")
def proponer_ingreso(datos: Ingreso, demo_id: DemoId, sesion: Db):
    return _validar(proponer.proponer_ingreso, sesion, demo_id, a_centavos(datos.monto), datos.contraparte)


@router.get("/proveedores")
def proveedores(demo_id: DemoId, sesion: Db):
    return consultas.proveedores(sesion, demo_id)


@router.post("/proveedores/proponer")
def proponer_proveedor(datos: ProveedorIn, demo_id: DemoId, sesion: Db):
    """Solo propone. Entra a la libreta cuando la persona confirma la tarjeta."""
    return _validar(
        proponer.proponer_proveedor,
        sesion,
        demo_id,
        datos.nombre,
        datos.destino_tipo,
        datos.destino_valor,
        datos.dominio_correo,
    )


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
def reiniciar(demo_id: DemoId, sesion: Db, request: Request, perfil: Perfil):
    visitantes.reiniciar(sesion, demo_id, perfil)
    return _resumen(sesion, demo_id, request, perfil)


@router.get("/freelancer/plan")
def ver_plan_freelancer(demo_id: DemoId, sesion: Db, request: Request):
    _exigir_freelancer()
    return freelancer.leer_plan(sesion, demo_id, request.app.state.precios, request.app.state.fuente_saldo)


@router.get("/freelancer/ejemplo")
def ejemplo_plan_freelancer():
    _exigir_freelancer()
    return datos_demo.plan_freelancer_ejemplo()


@router.put("/freelancer/plan")
def guardar_plan_freelancer(datos: PlanFreelancerIn, demo_id: DemoId, sesion: Db, request: Request):
    _exigir_freelancer()
    _validar(
        freelancer.guardar_plan,
        sesion,
        demo_id,
        [p.model_dump() for p in datos.proyectos],
        [g.model_dump() for g in datos.gastos],
        [m.model_dump() for m in datos.metas],
    )
    return freelancer.leer_plan(sesion, demo_id, request.app.state.precios, request.app.state.fuente_saldo)


@router.post("/freelancer/ingreso-cop")
def proponer_ingreso_cop(datos: IngresoCopIn, demo_id: DemoId, sesion: Db, request: Request):
    _exigir_freelancer()
    return _validar(
        freelancer.proponer_ingreso_cop,
        sesion,
        demo_id,
        datos.monto_cop,
        datos.contraparte,
        request.app.state.precios,
        datos.proyecto_id,
    )


@router.post("/freelancer/proyectos/{proyecto_id}/cobrar")
def proponer_cobro_proyecto(proyecto_id: int, demo_id: DemoId, sesion: Db):
    _exigir_freelancer()
    return _validar(freelancer.proponer_cobro_proyecto, sesion, demo_id, proyecto_id)


def _validar(funcion, *argumentos):
    try:
        return funcion(*argumentos)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
