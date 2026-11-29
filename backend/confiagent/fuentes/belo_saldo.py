"""Puerto de lectura de saldo para el panel del freelancer.

La demo pública usa `SaldoSimulado` (regla del reto: sin datos ni cuentas reales de usuarios).
Un adaptador local de solo lectura sobre el MCP de Belo se puede conectar en `fuentes/`
implementando este mismo protocolo.
"""

from typing import Protocol


class FuenteDeSaldo(Protocol):
    def leer(self, saldo_simulado: int) -> dict:
        """Devuelve `saldo` (centavos), `origen` y `nota` explicativa."""


class SaldoSimulado:
    def leer(self, saldo_simulado: int) -> dict:
        return {
            "saldo": saldo_simulado,
            "origen": "simulador",
            "nota": "Saldo simulado en la demo pública; puerto listo para lectura MCP de Belo en local.",
        }
