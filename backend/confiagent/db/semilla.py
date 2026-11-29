"""Carga los datos inventados de la demo para un visitante."""

from datetime import date

from sqlalchemy.orm import Session

from .. import datos_demo
from ..dominio.dinero import a_centavos
from ..dominio.modelos import clave_nombre, clave_numero
from .modelos import Beneficiario, Movimiento, Regla


def sembrar(sesion: Session, demo_id: str, perfil: str = datos_demo.AGENCIA) -> None:
    reglas = datos_demo.reglas_iniciales(perfil)
    sesion.add(
        Regla(
            demo_id=demo_id,
            limite_por_pago=reglas.limite_por_pago,
            presupuesto_mes=reglas.presupuesto_mes,
            dias_monto_repetido=reglas.dias_monto_repetido,
        )
    )
    por_id = {}
    for item in datos_demo.beneficiarios(perfil):
        por_id[item["id"]] = item
        sesion.add(
            Beneficiario(
                demo_id=demo_id,
                clave=clave_nombre(item["nombre"]),
                nombre=item["nombre"],
                destino_tipo=item["destino"]["tipo"],
                destino_valor=item["destino"]["valor"],
                dominio_correo=item.get("dominio_correo", ""),
            )
        )
    for item in datos_demo.historial(perfil):
        pago = item["tipo"] == "pago"
        sesion.add(
            Movimiento(
                demo_id=demo_id,
                fecha=date.fromisoformat(item["fecha"]),
                tipo=item["tipo"],
                contraparte=item["contraparte"],
                clave_beneficiario=clave_nombre(por_id[item["beneficiario_id"]]["nombre"]) if pago else None,
                numero=item.get("numero_factura"),
                clave_numero=clave_numero(item["numero_factura"]) if pago else None,
                monto=a_centavos(item["monto"]),
                comision=a_centavos(item["comision"]),
            )
        )
