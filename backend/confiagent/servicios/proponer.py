"""Crea propuestas. Nada de lo que hay aquí mueve plata ni cambia reglas."""

import secrets
from datetime import timedelta

from sqlalchemy.orm import Session

from ..config import MINUTOS_VIGENCIA_PROPUESTA
from ..db.modelos import Evento, Factura, Propuesta, ahora
from ..dominio.dinero import a_texto, formato
from ..dominio.juez import evaluar, explicar
from ..dominio.modelos import Contexto, Destino, Estado, Lectura, Veredicto, clave_nombre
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


def tarjeta_pago(propuesta: Propuesta, factura: Factura, actual: Contexto) -> dict:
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
    }


def proponer_pago(sesion: Session, demo_id: str, lectura: Lectura, texto: str) -> dict:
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
        comision=veredicto.comision,
        total=veredicto.total,
        estado=veredicto.estado.value,
        motivos=motivos_explicados(lectura, actual, veredicto),
        texto=texto,
    )
    sesion.add(factura)
    sesion.flush()
    propuesta = _propuesta(sesion, demo_id, "pago", {}, factura.id)
    if veredicto.estado == Estado.FRENADA:
        detalle = f"Factura {lectura.numero} de {lectura.beneficiario}: " + ", ".join(veredicto.motivos)
        sesion.add(Evento(demo_id=demo_id, accion="frenada", detalle=detalle))
    sesion.commit()
    return tarjeta_pago(propuesta, factura, actual)


def proponer_ingreso(sesion: Session, demo_id: str, monto: int, contraparte: str) -> dict:
    if monto <= 0:
        raise ValueError("El ingreso debe ser mayor que cero.")
    contraparte = contraparte.strip()[:200] or "Cliente"
    propuesta = _propuesta(sesion, demo_id, "ingreso", {"monto": monto, "contraparte": contraparte})
    sesion.commit()
    return {
        "tipo": "ingreso",
        "propuesta_id": propuesta.id,
        "monto": a_texto(monto),
        "contraparte": contraparte,
        "texto": f"Registrar un ingreso de {formato(monto)} de {contraparte}.",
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
