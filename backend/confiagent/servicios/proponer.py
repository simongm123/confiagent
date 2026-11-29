"""Crea propuestas. Nada de lo que hay aquí mueve plata ni cambia reglas."""

import re
import secrets
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import MINUTOS_VIGENCIA_PROPUESTA
from ..db.modelos import Factura, Propuesta, ahora
from ..dominio.dinero import a_texto, formato
from ..dominio.juez import contrafactual, evaluar, explicar
from ..dominio.modelos import Contexto, Destino, Estado, Lectura, Veredicto, clave_nombre
from . import auditoria
from .consultas import advertencia_proveedor, problema_proveedor
from .consultas import contexto as leer_contexto


def _propuesta(sesion: Session, demo_id: str, tipo: str, datos: dict, factura_id: int | None = None):
    propuesta = Propuesta(
        id=secrets.token_hex(16),
        demo_id=demo_id,
        tipo=tipo,
        datos=datos,
        factura_id=factura_id,
        vence=ahora() + timedelta(minutes=MINUTOS_VIGENCIA_PROPUESTA),
    )
    sesion.add(propuesta)
    return propuesta


def motivos_explicados(lectura: Lectura, actual: Contexto, veredicto: Veredicto) -> list[dict]:
    return [{"codigo": m.value, "texto": explicar(m, lectura, actual, veredicto)} for m in veredicto.motivos]


def _lectura_de_factura(factura: Factura) -> Lectura:
    destino = Destino(factura.destino_tipo, factura.destino_valor) if factura.destino_tipo and factura.destino_valor else None
    return Lectura(
        beneficiario=factura.beneficiario,
        numero=factura.numero,
        monto=factura.monto,
        moneda=factura.moneda,
        destino=destino,
        sospechas=tuple(factura.sospechas),
        remitente=factura.remitente or None,
        responder_a=factura.responder_a or None,
    )


def tarjeta_pago(
    propuesta: Propuesta, factura: Factura, actual: Contexto, veredicto: Veredicto | None = None
) -> dict:
    lectura = _lectura_de_factura(factura)
    if veredicto is None:
        veredicto = evaluar(lectura, actual)
    registrado: Destino | None = actual.beneficiarios.get(clave_nombre(factura.beneficiario or ""))
    saldo_despues = actual.saldo - factura.total if factura.total and factura.estado != "frenada" else None
    return {
        "tipo": "pago",
        "propuesta_id": propuesta.id,
        "estado": factura.estado,
        "motivos": factura.motivos,
        "beneficiario": factura.beneficiario,
        "numero": factura.numero,
        "monto": a_texto(factura.monto),
        "comision": a_texto(factura.comision),
        "total": a_texto(factura.total),
        "destino": (
            {"tipo": factura.destino_tipo, "valor": factura.destino_valor} if factura.destino_tipo else None
        ),
        "destino_registrado": (
            {"tipo": registrado.tipo, "valor": registrado.valor} if registrado else None
        ),
        "saldo_despues": a_texto(saldo_despues),
        "vence": propuesta.vence.isoformat() + "Z",
        "minutos_vigencia": MINUTOS_VIGENCIA_PROPUESTA,
        "contrafactual": contrafactual(lectura, actual, veredicto),
    }


def proponer_pago(sesion: Session, demo_id: str, lectura: Lectura) -> dict:
    """Pasa la factura por el juez y la deja esperando el botón (o frenada, con el motivo)."""
    actual = leer_contexto(sesion, demo_id)
    veredicto = evaluar(lectura, actual)
    factura = Factura(
        demo_id=demo_id,
        beneficiario=lectura.beneficiario,
        numero=lectura.numero,
        monto=lectura.monto,
        moneda=lectura.moneda,
        destino_tipo=lectura.destino.tipo if lectura.destino else None,
        destino_valor=lectura.destino.valor if lectura.destino else None,
        sospechas=list(lectura.sospechas),
        remitente=(lectura.remitente or "")[:320],
        responder_a=(lectura.responder_a or "")[:320],
        comision=veredicto.comision,
        total=veredicto.total,
        estado=veredicto.estado.value,
        motivos=motivos_explicados(lectura, actual, veredicto),
    )
    sesion.add(factura)
    sesion.flush()
    propuesta = _propuesta(sesion, demo_id, "pago", {}, factura.id)
    if veredicto.estado in (Estado.FRENADA, Estado.POR_VERIFICAR):
        detalle = (
            f"Factura {lectura.numero or 'sin número'} de {lectura.beneficiario or 'sin beneficiario'}: "
            + ", ".join(veredicto.motivos)
        )
        auditoria.registrar(sesion, demo_id, veredicto.estado.value, detalle)
    sesion.commit()
    return tarjeta_pago(propuesta, factura, actual, veredicto)


def pendientes(sesion: Session, demo_id: str) -> list[dict]:
    """Propuestas de pago pendientes y vigentes para recuperarlas al recargar la página."""
    filas = sesion.execute(
        select(Propuesta, Factura)
        .join(Factura, Propuesta.factura_id == Factura.id)
        .where(
            Propuesta.demo_id == demo_id,
            Propuesta.tipo == "pago",
            Propuesta.estado == "pendiente",
            Propuesta.vence > ahora(),
            Factura.situacion == "pendiente",
        )
        .order_by(Propuesta.creada.asc())
    ).all()
    if not filas:
        return []
    actual = leer_contexto(sesion, demo_id)
    return [tarjeta_pago(propuesta, factura, actual) for propuesta, factura in filas]


def proponer_ingreso(
    sesion: Session, demo_id: str, monto: int, contraparte: str, extra: dict | None = None, texto: str | None = None
) -> dict:
    if monto <= 0:
        raise ValueError("El ingreso debe ser mayor que cero.")
    contraparte = contraparte.strip()[:200] or "Cliente"
    datos = {"monto": monto, "contraparte": contraparte, **(extra or {})}
    propuesta = _propuesta(sesion, demo_id, "ingreso", datos)
    sesion.commit()
    return {
        "tipo": "ingreso",
        "propuesta_id": propuesta.id,
        "monto": a_texto(monto),
        "contraparte": contraparte,
        "texto": texto or f"Registrar un ingreso de {formato(monto)} de {contraparte}.",
    }


def proponer_regla(sesion: Session, demo_id: str, limite: int | None, presupuesto: int | None) -> dict:
    cambios = {"limite_por_pago": limite, "presupuesto_mes": presupuesto}
    cambios = {nombre: valor for nombre, valor in cambios.items() if valor is not None}
    if not cambios or any(valor <= 0 for valor in cambios.values()):
        raise ValueError("Indica un límite por pago o un presupuesto mayor que cero.")
    propuesta = _propuesta(sesion, demo_id, "regla", cambios)
    sesion.commit()
    nombres = {"limite_por_pago": "límite por pago", "presupuesto_mes": "presupuesto del mes"}
    return {
        "tipo": "regla",
        "propuesta_id": propuesta.id,
        "cambios": {nombre: a_texto(valor) for nombre, valor in cambios.items()},
        "texto": "Cambiar " + " y ".join(f"{nombres[n]} a {formato(v)}" for n, v in cambios.items()) + ".",
    }


_DOMINIO = re.compile(r"[a-z0-9-]+(\.[a-z0-9-]+)+")
NOMBRE_DESTINO = {"belotag": "Belotag", "red_1": "Red 1", "red_2": "Red 2"}


def proponer_proveedor(
    sesion: Session, demo_id: str, nombre: str, destino_tipo: str, destino_valor: str, dominio: str
) -> dict:
    """Solo la llama el formulario de la persona. La IA no tiene una herramienta para esto."""
    nombre, valor = " ".join(nombre.split()), destino_valor.strip()
    dominio = dominio.strip().lower().lstrip("@")
    if not clave_nombre(nombre):
        raise ValueError("Escribe el nombre del proveedor.")
    if not valor or any(letra.isspace() for letra in valor):
        raise ValueError("La cuenta no puede ir vacía ni tener espacios.")
    if dominio and not _DOMINIO.fullmatch(dominio):
        raise ValueError("El dominio del correo va así: empresa.com")
    problema = problema_proveedor(sesion, demo_id, nombre, dominio)
    if problema:
        raise ValueError(problema)
    datos = {"nombre": nombre, "destino_tipo": destino_tipo, "destino_valor": valor, "dominio_correo": dominio}
    alerta = advertencia_proveedor(sesion, demo_id, nombre, Destino(destino_tipo, valor))
    propuesta = _propuesta(sesion, demo_id, "proveedor", datos)
    sesion.commit()
    correo = f", correo @{dominio}" if dominio else ""
    return {
        "tipo": "proveedor",
        "propuesta_id": propuesta.id,
        "texto": (
            f"Agregar a {nombre} como proveedor de confianza ({NOMBRE_DESTINO[destino_tipo]} · {valor}{correo}). "
            "Comprueba la cuenta por un contacto que ya tenías."
        ),
        "alerta": alerta,
    }
