"""Lee los datos inventados de la demo (carpeta datos/) y los convierte a tipos del dominio."""

import json
from datetime import date
from functools import cache
from pathlib import Path

from .dominio.dinero import a_centavos
from .dominio.modelos import Destino, Lectura, Reglas

CARPETA = Path(__file__).resolve().parent.parent / "datos"

AGENCIA, FREELANCER = "agencia", "freelancer"
PERFILES = {AGENCIA: CARPETA, FREELANCER: CARPETA / "freelancer"}


@cache
def _leer(nombre: str, perfil: str = AGENCIA):
    return json.loads((PERFILES[perfil] / f"{nombre}.json").read_text(encoding="utf-8"))


def escenario(perfil: str = AGENCIA) -> dict:
    return _leer("escenario", perfil)


def beneficiarios(perfil: str = AGENCIA) -> list[dict]:
    return _leer("beneficiarios", perfil)


def historial(perfil: str = AGENCIA) -> list[dict]:
    return _leer("historial", perfil)


def casos(perfil: str = AGENCIA) -> list[dict]:
    return _leer("casos", perfil)


def correos(perfil: str = AGENCIA) -> list[dict]:
    """Correos de cobro inventados. Por ahora solo los tiene el perfil de agencia."""
    return _leer("correos", perfil) if (PERFILES[perfil] / "correos.json").exists() else []


def plan_freelancer_ejemplo() -> dict:
    return _leer("plan_ejemplo", FREELANCER)


def holdout() -> list[dict]:
    return _leer("holdout")


def recorrido() -> list[dict]:
    return _leer("recorrido")


def caso(identificador: str, perfil: str = AGENCIA) -> dict | None:
    todos = [*casos(perfil), *correos(perfil)]
    return next((item for item in todos if item["id"] == identificador), None)


def hoy() -> date:
    """La demo vive en una fecha fija para que los resultados no cambien con el calendario."""
    return date.fromisoformat(escenario()["fecha_de_hoy"])


def reglas_iniciales(perfil: str = AGENCIA) -> Reglas:
    reglas = escenario(perfil)["reglas"]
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
