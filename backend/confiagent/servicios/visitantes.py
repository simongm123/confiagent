"""Un espacio de demo por visitante, sin login."""

import secrets

from sqlalchemy import delete
from sqlalchemy.orm import Session

from .. import datos_demo
from ..db.modelos import (
    Beneficiario,
    Demo,
    Evento,
    Factura,
    GastoRecurrente,
    MetaAhorro,
    Movimiento,
    Propuesta,
    ProyectoFreelancer,
    Regla,
)
from ..db.semilla import sembrar


def crear_demo(sesion: Session, perfil: str = datos_demo.AGENCIA) -> str:
    demo_id = secrets.token_hex(16)
    sesion.add(Demo(id=demo_id))
    sesion.flush()
    sembrar(sesion, demo_id, perfil)
    sesion.commit()
    return demo_id


def existe(sesion: Session, demo_id: str) -> bool:
    return sesion.get(Demo, demo_id) is not None


def reiniciar(sesion: Session, demo_id: str, perfil: str = datos_demo.AGENCIA) -> None:
    """Vuelve al estado inicial. El consumo de tokens no se borra: de él depende el tope."""
    for modelo in (
        Propuesta,
        Movimiento,
        Factura,
        Beneficiario,
        Regla,
        Evento,
        ProyectoFreelancer,
        GastoRecurrente,
        MetaAhorro,
    ):
        sesion.execute(delete(modelo).where(modelo.demo_id == demo_id))
    demo = sesion.get(Demo, demo_id)
    if demo is not None:
        demo.plan_configurado = False
    sembrar(sesion, demo_id, perfil)
    sesion.commit()
