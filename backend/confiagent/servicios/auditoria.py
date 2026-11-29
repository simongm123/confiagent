"""Bitácora auditable encadenada con SHA-256 por demo."""

import hashlib
import json
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db.modelos import Evento, ahora

GENESIS = "0" * 64


def calcular_hash(demo_id: str, accion: str, detalle: str, fecha: datetime, hash_previo: str) -> str:
    """Huella SHA-256 sobre JSON canónico del evento y su eslabón anterior."""
    carga = {
        "demo_id": demo_id,
        "accion": accion,
        "detalle": detalle,
        "fecha": fecha.isoformat(timespec="microseconds"),
        "hash_previo": hash_previo,
    }
    canonico = json.dumps(carga, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonico.encode("utf-8")).hexdigest()


def registrar(sesion: Session, demo_id: str, accion: str, detalle: str) -> Evento:
    """Agrega un evento encadenado al último registrado en la demo."""
    ultimo = sesion.scalar(
        select(Evento).where(Evento.demo_id == demo_id).order_by(Evento.id.desc()).limit(1)
    )
    hash_previo = ultimo.hash_actual if ultimo and ultimo.hash_actual else GENESIS
    fecha = ahora()
    hash_actual = calcular_hash(demo_id, accion, detalle, fecha, hash_previo)
    evento = Evento(
        demo_id=demo_id,
        accion=accion,
        detalle=detalle,
        fecha=fecha,
        hash_previo=hash_previo,
        hash_actual=hash_actual,
    )
    sesion.add(evento)
    sesion.flush()
    return evento


def consultar(sesion: Session, demo_id: str) -> dict:
    """Devuelve los eventos (más reciente primero) y verifica la integridad completa de la cadena."""
    filas = list(
        sesion.scalars(select(Evento).where(Evento.demo_id == demo_id).order_by(Evento.id.asc()))
    )
    esperado = GENESIS
    integra = True
    items = []
    for evento in filas:
        calculado = calcular_hash(evento.demo_id, evento.accion, evento.detalle, evento.fecha, evento.hash_previo)
        if evento.hash_previo != esperado or evento.hash_actual != calculado:
            integra = False
        esperado = evento.hash_actual
        items.append(
            {
                "id": evento.id,
                "fecha": evento.fecha.isoformat() + "Z",
                "accion": evento.accion,
                "detalle": evento.detalle,
                "hash": evento.hash_actual,
                "hash_previo": evento.hash_previo,
            }
        )
    return {
        "integra": integra,
        "total": len(filas),
        "cabeza": filas[-1].hash_actual if filas else None,
        "eventos": items[::-1],
    }
