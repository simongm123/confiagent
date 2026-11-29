"""Lee los datos inventados de la demo (carpeta datos/) y los convierte a tipos del dominio."""

import json
from datetime import date
from functools import cache
from pathlib import Path

from .dominio.dinero import a_centavos
from .dominio.modelos import Destino, Lectura, Reglas

CARPETA = Path(__file__).resolve().parent.parent / "datos"


@cache
def _leer(nombre: str):
    return json.loads((CARPETA / f"{nombre}.json").read_text(encoding="utf-8"))


def escenario() -> dict:
    return _leer("escenario")


def beneficiarios() -> list[dict]:
    return _leer("beneficiarios")


def historial() -> list[dict]:
    return _leer("historial")


def casos() -> list[dict]:
    return _leer("casos")


def holdout() -> list[dict]:
    return _leer("holdout")


def recorrido() -> list[dict]:
    return _leer("recorrido")


def caso(identificador: str) -> dict | None:
    return next((item for item in casos() if item["id"] == identificador), None)


def hoy() -> date:
    """La demo vive en una fecha fija para que los resultados no cambien con el calendario."""
    return date.fromisoformat(escenario()["fecha_de_hoy"])


def reglas_iniciales() -> Reglas:
    reglas = escenario()["reglas"]
    return Reglas(
        limite_por_pago=a_centavos(reglas["limite_por_pago"]),
        presupuesto_mes=a_centavos(reglas["presupuesto_mes"]),
        dias_monto_repetido=reglas["dias_monto_repetido"],
    )


def a_lectura(extraccion: dict) -> Lectura:
    destino = extraccion.get("destino")
    return Lectura(
        beneficiario=extraccion.get("beneficiario"),
        numero=extraccion.get("numero"),
        monto=a_centavos(extraccion.get("monto")),
        moneda=extraccion.get("moneda"),
        destino=Destino(destino["tipo"], destino["valor"]) if destino else None,
        sospechas=tuple(extraccion.get("texto_sospechoso") or ()),
    )
