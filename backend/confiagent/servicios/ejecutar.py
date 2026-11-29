"""Lo único que mueve plata o cambia reglas. Se llama desde el botón de la persona, nunca desde un agente."""

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from .. import datos_demo
from ..db.modelos import (
    Beneficiario,
    Demo,
    Factura,
    MetaAhorro,
    Movimiento,
    Propuesta,
    ProyectoFreelancer,
    Regla,
    ahora,
)
from ..dominio.correo import dominio
from ..dominio.dinero import formato
from ..dominio.juez import evaluar
from ..dominio.modelos import Destino, Estado, Lectura, clave_nombre, clave_numero
from ..pagos.puerta import PuertaDePagos
from . import auditoria
from .consultas import contexto as leer_contexto
from .consultas import problema_proveedor
from .proponer import motivos_explicados


class Rechazo(Exception):
    """La operación no se hizo. El mensaje es para la persona."""


def _tomar(sesion: Session, demo_id: str, propuesta_id: str) -> Propuesta:
    # La actualización bloquea la demo: dos confirmaciones simultáneas van en fila.
    sesion.execute(update(Demo).where(Demo.id == demo_id).values(version=Demo.version + 1))
    propuesta = sesion.scalar(
        select(Propuesta)
        .where(Propuesta.id == propuesta_id, Propuesta.demo_id == demo_id)
        .execution_options(populate_existing=True)
    )
    if propuesta is None:
        raise Rechazo("No encontré esa propuesta.")
    return propuesta


def confirmar(
    sesion: Session, demo_id: str, propuesta_id: str, verificado: bool, puerta: PuertaDePagos
) -> dict:
    """Todo o nada: si algo falla, no queda nada a medias."""
    try:
        propuesta = _tomar(sesion, demo_id, propuesta_id)
        if propuesta.estado == "ejecutada":
            sesion.rollback()
            return {"repetido": True, "mensaje": "Esto ya estaba confirmado. No se repitió."}
        if propuesta.estado != "pendiente":
            raise Rechazo("Esa propuesta ya se rechazó.")
        if ahora() > propuesta.vence:
            raise Rechazo("La propuesta venció. Vuelve a pedirla.")

        if propuesta.tipo == "pago":
            mensaje = _pagar(sesion, demo_id, propuesta, verificado, puerta)
        elif propuesta.tipo == "ingreso":
            mensaje = _ingresar(sesion, demo_id, propuesta)
        elif propuesta.tipo == "proveedor":
            mensaje = _agregar_proveedor(sesion, demo_id, propuesta)
        else:
            mensaje = _cambiar_reglas(sesion, demo_id, propuesta)

        propuesta.estado = "ejecutada"
        auditoria.registrar(sesion, demo_id, f"aprobado_{propuesta.tipo}", mensaje)
        sesion.commit()
        return {"repetido": False, "mensaje": mensaje}
    except Exception:
        sesion.rollback()
        raise


def _pagar(
    sesion: Session, demo_id: str, propuesta: Propuesta, verificado: bool, puerta: PuertaDePagos
) -> str:
    factura = sesion.get(Factura, propuesta.factura_id)
    destino = Destino(factura.destino_tipo, factura.destino_valor) if factura.destino_tipo else None
    lectura = Lectura(
        factura.beneficiario, factura.numero, factura.monto, factura.moneda, destino,
        tuple(factura.sospechas),
        factura.remitente or None,
        factura.responder_a or None,
    )
    # Se revisa otra vez: el saldo, el presupuesto, las reglas o los pagos pueden haber cambiado.
    actual = leer_contexto(sesion, demo_id)
    veredicto = evaluar(lectura, actual)
    explicados = motivos_explicados(lectura, actual, veredicto)

    if veredicto.estado == Estado.FRENADA:
        raise Rechazo("No se puede pagar. " + " ".join(m["texto"] for m in explicados))
    if veredicto.estado == Estado.POR_VERIFICAR:
        vistos = {m["codigo"] for m in factura.motivos}
        if not verificado or not {m.value for m in veredicto.motivos} <= vistos:
            raise Rechazo("Falta verificar antes de pagar. " + " ".join(m["texto"] for m in explicados))

    movimiento = Movimiento(
        demo_id=demo_id,
        fecha=datos_demo.hoy(),
        tipo="pago",
        contraparte=lectura.beneficiario,
        clave_beneficiario=clave_nombre(lectura.beneficiario),
        numero=lectura.numero,
        clave_numero=clave_numero(lectura.numero),
        monto=lectura.monto,
        comision=veredicto.comision,
        factura_id=factura.id,
        origen=puerta.origen,
    )
    sesion.add(movimiento)
    sesion.flush()
    movimiento.referencia = puerta.enviar(destino, lectura.monto, veredicto.comision, propuesta.id)

    if clave_nombre(lectura.beneficiario) not in actual.beneficiarios:
        sesion.add(
            Beneficiario(
                demo_id=demo_id,
                clave=clave_nombre(lectura.beneficiario),
                nombre=lectura.beneficiario,
                destino_tipo=destino.tipo,
                destino_valor=destino.valor,
                # Un proveedor nuevo queda en la libreta solo porque la persona aprobó pagarle.
                dominio_correo=dominio(lectura.remitente) if lectura.remitente else "",
            )
        )
    factura.situacion = "pagada"
    comision = f"Comisión: {formato(veredicto.comision)}. " if veredicto.comision else ""
    return (
        f"Pagué {formato(lectura.monto)} a {lectura.beneficiario} por la factura {lectura.numero}, "
        f"que aprobaste. {comision}"
        f"Quedan {formato(actual.saldo - veredicto.total)}. Pago simulado ({movimiento.referencia})."
    )


def _ingresar(sesion: Session, demo_id: str, propuesta: Propuesta) -> str:
    monto, contraparte = propuesta.datos["monto"], propuesta.datos["contraparte"]
    sesion.add(
        Movimiento(
            demo_id=demo_id, fecha=datos_demo.hoy(), tipo="ingreso", contraparte=contraparte, monto=monto
        )
    )
    notas: list[str] = []
    proyecto_id = propuesta.datos.get("proyecto_id")
    if proyecto_id is not None:
        proyecto = sesion.get(ProyectoFreelancer, proyecto_id)
        if proyecto is not None and proyecto.demo_id == demo_id:
            proyecto.estado = "cobrado"
            notas.append(f"Proyecto «{proyecto.nombre}» marcado como cobrado.")

    apartado = 0
    for item in propuesta.datos.get("aportes_metas") or ():
        meta = sesion.get(MetaAhorro, item["meta_id"])
        if meta is not None and meta.demo_id == demo_id and item["monto"] > 0:
            meta.ahorrado += item["monto"]
            apartado += item["monto"]
    if apartado > 0:
        notas.append(f"Apartado a metas: {formato(apartado)}.")

    sesion.flush()
    saldo = leer_contexto(sesion, demo_id).saldo
    extra = f" {' '.join(notas)}" if notas else ""
    return f"Registré el ingreso de {formato(monto)} de {contraparte}.{extra} Saldo: {formato(saldo)}."


def _cambiar_reglas(sesion: Session, demo_id: str, propuesta: Propuesta) -> str:
    reglas = sesion.get(Regla, demo_id)
    for nombre in ("limite_por_pago", "presupuesto_mes"):
        if nombre in propuesta.datos:
            setattr(reglas, nombre, propuesta.datos[nombre])
    sesion.flush()
    limite = formato(reglas.limite_por_pago) if reglas.limite_por_pago else "sin definir"
    presupuesto = formato(reglas.presupuesto_mes) if reglas.presupuesto_mes else "sin definir"
    return f"Reglas actualizadas. Límite por pago: {limite}. Presupuesto del mes: {presupuesto}."


def _agregar_proveedor(sesion: Session, demo_id: str, propuesta: Propuesta) -> str:
    datos = propuesta.datos
    problema = problema_proveedor(sesion, demo_id, datos["nombre"], datos["dominio_correo"])
    if problema:
        raise Rechazo(problema)
    sesion.add(Beneficiario(demo_id=demo_id, clave=clave_nombre(datos["nombre"]), **datos))
    return f"Agregué a {datos['nombre']} a tus proveedores de confianza."


def _detalle_rechazo(sesion: Session, propuesta: Propuesta) -> str:
    if propuesta.factura_id:
        factura = sesion.get(Factura, propuesta.factura_id)
        if factura is not None:
            factura.situacion = "rechazada"
            extra = f" ({formato(factura.total)})" if factura.total else ""
            return f"Factura {factura.numero or 'sin número'} de {factura.beneficiario or 'sin beneficiario'}{extra}"
    if propuesta.tipo == "ingreso":
        return f"Ingreso de {formato(propuesta.datos['monto'])} de {propuesta.datos['contraparte']}"
    if propuesta.tipo == "proveedor":
        return f"Proveedor {propuesta.datos['nombre']}"
    return "Cambio de reglas rechazado"


def rechazar(sesion: Session, demo_id: str, propuesta_id: str) -> dict:
    try:
        propuesta = _tomar(sesion, demo_id, propuesta_id)
        if propuesta.estado == "ejecutada":
            raise Rechazo("Eso ya se había confirmado; no se puede rechazar.")
        propuesta.estado = "rechazada"
        detalle = _detalle_rechazo(sesion, propuesta)
        auditoria.registrar(sesion, demo_id, f"rechazado_{propuesta.tipo}", detalle)
        sesion.commit()
        return {"mensaje": "Rechazado. No se movió plata ni cambió nada."}
    except Exception:
        sesion.rollback()
        raise
