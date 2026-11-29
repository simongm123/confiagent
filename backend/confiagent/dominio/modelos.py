"""Tipos del dominio. Sin base de datos, agentes ni web."""

import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date
from enum import StrEnum

MONEDA = "USDT"


class TipoDestino(StrEnum):
    BELOTAG = "belotag"
    RED_1 = "red_1"
    RED_2 = "red_2"


# Valores de ejemplo para la demo (centavos), iguales a datos/escenario.json.
COMISIONES: dict[str, int] = {"belotag": 0, "red_1": 100, "red_2": 200}


class Estado(StrEnum):
    LISTA = "lista"
    POR_VERIFICAR = "por_verificar"
    FRENADA = "frenada"


class Motivo(StrEnum):
    DATOS_INCOMPLETOS = "DATOS_INCOMPLETOS"
    DESTINO_CAMBIADO = "DESTINO_CAMBIADO"
    FACTURA_REPETIDA = "FACTURA_REPETIDA"
    SIN_REGLAS = "SIN_REGLAS"
    SOBRE_LIMITE = "SOBRE_LIMITE"
    SOBRE_PRESUPUESTO = "SOBRE_PRESUPUESTO"
    SALDO_INSUFICIENTE = "SALDO_INSUFICIENTE"
    BENEFICIARIO_NUEVO = "BENEFICIARIO_NUEVO"
    MONTO_REPETIDO_RECIENTE = "MONTO_REPETIDO_RECIENTE"
    TEXTO_SOSPECHOSO = "TEXTO_SOSPECHOSO"
    DOMINIO_PARECIDO = "DOMINIO_PARECIDO"
    REMITENTE_DISTINTO = "REMITENTE_DISTINTO"
    RESPONDER_DISTINTO = "RESPONDER_DISTINTO"


@dataclass(frozen=True)
class Destino:
    tipo: str
    valor: str

    def igual_a(self, otro: "Destino") -> bool:
        if self.tipo != otro.tipo:
            return False
        a, b = self.valor.strip(), otro.valor.strip()
        # El belotag no distingue mayúsculas; una dirección de red sí puede.
        return a.casefold() == b.casefold() if self.tipo == TipoDestino.BELOTAG else a == b


@dataclass(frozen=True)
class Lectura:
    """Lo que se leyó de una factura. Cualquier campo puede faltar."""

    beneficiario: str | None = None
    numero: str | None = None
    monto: int | None = None
    moneda: str | None = None
    destino: Destino | None = None
    sospechas: tuple[str, ...] = ()
    # Cabeceras de un correo de cobro. Las lee el código del texto original, nunca la IA.
    remitente: str | None = None
    responder_a: str | None = None


@dataclass(frozen=True)
class Reglas:
    limite_por_pago: int | None
    presupuesto_mes: int | None
    dias_monto_repetido: int = 7


@dataclass(frozen=True)
class PagoPrevio:
    clave_beneficiario: str
    clave_numero: str
    monto: int
    fecha: date


@dataclass(frozen=True)
class Contexto:
    """Todo lo que el juez necesita saber además de la factura."""

    saldo: int
    gastado_mes: int
    reglas: Reglas
    hoy: date
    beneficiarios: dict[str, Destino] = field(default_factory=dict)  # clave -> destino registrado
    pagos: tuple[PagoPrevio, ...] = ()
    dominios: dict[str, str] = field(default_factory=dict)  # clave -> dominio de correo registrado


@dataclass(frozen=True)
class Veredicto:
    estado: Estado
    motivos: tuple[Motivo, ...]
    comision: int | None
    total: int | None


_HOMOGLIFOS = str.maketrans(
    "аАвВеЕіІјЈкКмМнНоОрРсСтТуУхХαΑβΒεΕηΗιΙκΚμΜνΝοΟρΡτΤυΥχΧ",
    "aAbBeEiIjJkKmMhHoOpPcCtTyYxXaAbBeEhHiIkKmMnNoOpPtTyYxX",
)


def plegar_texto(texto: str) -> str:
    """Normaliza NFKC y pliega homóglifos cirílicos/griegos a su equivalente latino."""
    return unicodedata.normalize("NFKC", texto).translate(_HOMOGLIFOS)


def clave_nombre(nombre: str) -> str:
    """'Estudio Ñandú' y 'estudio nandu' son el mismo beneficiario."""
    sin_tildes = unicodedata.normalize("NFKD", plegar_texto(nombre)).encode("ascii", "ignore").decode()
    return " ".join(sin_tildes.lower().split())


def clave_numero(numero: str) -> str:
    """'EN-2026-088' y 'en 2026 088' son la misma factura."""
    return re.sub(r"[^A-Z0-9]", "", plegar_texto(numero).upper())
