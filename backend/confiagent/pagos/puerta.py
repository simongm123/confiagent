"""Interfaz de pagos. Solo `servicios.ejecutar` la usa, y solo después del botón de la persona."""

from typing import Protocol

from ..dominio.modelos import Destino


class PuertaDePagos(Protocol):
    origen: str

    def enviar(self, destino: Destino, monto: int, comision: int, clave: str) -> str:
        """Envía el pago y devuelve su referencia. `clave` evita pagar dos veces."""
