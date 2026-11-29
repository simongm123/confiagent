"""Pagos simulados. No mueve plata."""

from ..dominio.modelos import Destino


class Simulador:
    origen = "simulador"

    def enviar(self, destino: Destino, monto: int, comision: int, clave: str) -> str:
        return f"SIM-{clave[:12].upper()}"
