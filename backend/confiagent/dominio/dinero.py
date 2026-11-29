"""Montos en centavos enteros. Nunca se usa coma flotante."""

import re
from decimal import Decimal

_DECIMAL = re.compile(r"^-?\d{1,12}(\.\d{1,2})?$")


def a_centavos(texto: str | None) -> int | None:
    """'1500.00' -> 150000. Devuelve None si no es un decimal con máximo dos cifras."""
    if texto is None or not _DECIMAL.match(texto.strip()):
        return None
    return int(Decimal(texto.strip()) * 100)


def a_texto(centavos: int | None) -> str | None:
    """150000 -> '1500.00' (formato de la API y de los datos de prueba)."""
    if centavos is None:
        return None
    signo = "-" if centavos < 0 else ""
    enteros, resto = divmod(abs(centavos), 100)
    return f"{signo}{enteros}.{resto:02d}"


def formato(centavos: int) -> str:
    """120050 -> '1.200,50 USDT' (para las explicaciones)."""
    signo = "-" if centavos < 0 else ""
    enteros, resto = divmod(abs(centavos), 100)
    return f"{signo}{enteros:,}".replace(",", ".") + f",{resto:02d} USDT"
