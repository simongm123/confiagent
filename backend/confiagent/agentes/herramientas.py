"""Herramientas del orquestador: consultan o proponen. Ninguna mueve plata ni cambia reglas.

Todas devuelven una tarjeta armada por el código y evitan que el modelo la reescriba.
El visitante sale de la sesión (user_id), nunca de algo que escriba el modelo.
"""

from google.adk.tools.tool_context import ToolContext

from ..dominio.dinero import a_centavos, formato
from ..dominio.texto import detectar_sospechas, numeros_en, validar_contra_texto, varias_facturas
from ..servicios import consultas, freelancer, proponer
from .lector import Lector

NO_DESDE_DOCUMENTO = "Ese cambio no lo preparo desde un documento. Escríbelo tú en un mensaje corto."


def _mensaje_original(tool_context: ToolContext) -> str:
    contenido = tool_context.user_content
    return "".join(parte.text or "" for parte in (contenido.parts if contenido else []))


def _listo(tool_context: ToolContext, respuesta: dict) -> dict:
    tool_context.actions.skip_summarization = True  # las cifras las muestra el código
    return respuesta


def _aviso(tool_context: ToolContext, texto: str) -> dict:
    return _listo(tool_context, {"tipo": "aviso", "texto": texto})


def _orden_directa(texto: str) -> bool:
    """Un ingreso o una regla solo se proponen desde un mensaje corto y sin señales de alerta."""
    return len(texto) <= 300 and not detectar_sospechas(texto)


def _monto_escrito(valor: str, texto: str) -> int | None:
    """El monto que pide el modelo debe estar en lo que escribió la persona ('2000', '2.000' o '2 mil')."""
    centavos = a_centavos(valor)
    if centavos is None or centavos <= 0:
        return None
    escritos = numeros_en(texto)
    miles = "mil" in texto.lower() and any(numero * 1000 == centavos for numero in escritos)
    return centavos if centavos in escritos or miles else None


def crear_herramientas(fabrica, lector: Lector) -> list:
    async def preparar_pago(tool_context: ToolContext) -> dict:
        """Úsala cuando la persona pega una factura, una cuenta de cobro o datos de un pago por hacer."""
        demo_id, texto = tool_context.user_id, _mensaje_original(tool_context)
        if varias_facturas(texto):
            return _aviso(
                tool_context,
                "Veo más de una factura en tu mensaje. Envíalas una por una para revisar cada cuenta.",
            )
        lectura = validar_contra_texto(await lector.leer(demo_id, texto), texto)
        with fabrica() as sesion:
            return _listo(tool_context, proponer.proponer_pago(sesion, demo_id, lectura))

    def proponer_ingreso(monto: str, contraparte: str, tool_context: ToolContext) -> dict:
        """Úsala cuando la persona cuenta que le entró plata.

        Args:
            monto: decimal con punto y sin separador de miles, por ejemplo "2000.00".
            contraparte: quién le pagó; "Cliente" si no lo dice.
        """
        texto = _mensaje_original(tool_context)
        centavos = _monto_escrito(monto, texto)
        if not _orden_directa(texto):
            return _aviso(tool_context, NO_DESDE_DOCUMENTO)
        if centavos is None:
            return _aviso(tool_context, "No encontré el monto en tu mensaje. Escríbelo, por ejemplo: 2000.")
        with fabrica() as sesion:
            return _listo(
                tool_context, proponer.proponer_ingreso(sesion, tool_context.user_id, centavos, contraparte)
            )

    def proponer_cambio_de_reglas(
        tool_context: ToolContext, limite_por_pago: str = "", presupuesto_mes: str = ""
    ) -> dict:
        """Úsala cuando la persona quiere fijar o cambiar su límite por pago o su presupuesto del mes.

        Args:
            limite_por_pago: decimal sin separador de miles, o vacío si no cambia.
            presupuesto_mes: decimal sin separador de miles, o vacío si no cambia.
        """
        texto = _mensaje_original(tool_context)
        if not _orden_directa(texto):
            return _aviso(tool_context, NO_DESDE_DOCUMENTO)
        limite = _monto_escrito(limite_por_pago, texto) if limite_por_pago else None
        presupuesto = _monto_escrito(presupuesto_mes, texto) if presupuesto_mes else None
        if limite is None and presupuesto is None:
            return _aviso(tool_context, "Dime el monto, por ejemplo: máximo 500 por pago.")
        with fabrica() as sesion:
            return _listo(
                tool_context,
                proponer.proponer_regla(sesion, tool_context.user_id, limite, presupuesto),
            )

    def ver_resumen(tool_context: ToolContext) -> dict:
        """Úsala cuando preguntan por saldo, cuánto queda, qué falta por pagar o cuáles son las reglas."""
        with fabrica() as sesion:
            resumen = consultas.resumen(sesion, tool_context.user_id)
        cifra = {nombre: formato(a_centavos(resumen[nombre])) for nombre in ("saldo", "por_pagar", "libre")}
        reglas = {
            nombre: formato(a_centavos(resumen[nombre])) if resumen[nombre] else "sin definir"
            for nombre in ("limite_por_pago", "presupuesto_mes")
        }
        texto = (
            f"Saldo: {cifra['saldo']}. Por pagar: {cifra['por_pagar']}. Libre: {cifra['libre']}. "
            f"Límite por pago: {reglas['limite_por_pago']}. Presupuesto del mes: {reglas['presupuesto_mes']}, "
            f"gastado {formato(a_centavos(resumen['gastado_mes']))}."
        )
        return _listo(tool_context, {"tipo": "resumen", "texto": texto})

    def ver_movimientos(tool_context: ToolContext) -> dict:
        """Úsala cuando piden la tabla, el historial, los ingresos, los egresos o lo que se ha pagado."""
        return _listo(
            tool_context, {"tipo": "movimientos", "texto": "Abrí la tabla de ingresos y egresos."}
        )

    return [preparar_pago, proponer_ingreso, proponer_cambio_de_reglas, ver_resumen, ver_movimientos]


def crear_herramienta_plan_freelancer(fabrica):
    def ver_plan_freelancer(tool_context: ToolContext) -> dict:
        """Úsala cuando el freelancer pregunta por sus proyectos, quién le debe plata, cobros vencidos, gastos fijos o metas de ahorro."""
        with fabrica() as sesion:
            texto = freelancer.resumen_texto(sesion, tool_context.user_id)
        return _listo(tool_context, {"tipo": "resumen", "texto": texto})

    return ver_plan_freelancer
