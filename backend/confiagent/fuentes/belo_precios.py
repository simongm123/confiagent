"""Consulta en solo lectura los precios públicos de Belo (sin clave)."""

import time
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation

import httpx

from .. import config

_OBJETIVOS = {
    "COP": ("USDT/COLt",),
    "ARS": ("USDT/ARGt", "USDT/ARS"),
}


def _decimal_dos(crudo: str | None) -> str | None:
    if not crudo:
        return None
    try:
        return f"{Decimal(str(crudo)):.2f}"
    except (InvalidOperation, ValueError):
        return None


def _extraer_pares(filas: list[dict]) -> dict[str, dict]:
    por_codigo: dict[str, dict] = {}
    for fila in filas:
        codigo = fila.get("pairCode")
        if codigo and codigo not in por_codigo:
            por_codigo[codigo] = fila

    pares: dict[str, dict] = {}
    for moneda, codigos in _OBJETIVOS.items():
        for codigo in codigos:
            fila = por_codigo.get(codigo)
            if not fila:
                continue
            bid = _decimal_dos(fila.get("bid"))
            ask = _decimal_dos(fila.get("ask"))
            spread = _decimal_dos(fila.get("spread"))
            if bid and ask:
                pares[moneda] = {"par": codigo, "bid": bid, "ask": ask, "spread": spread or "0.00"}
                break
    return pares


class PreciosBelo:
    """Cliente con caché por TTL y degradación segura ante fallos de red."""

    def __init__(
        self,
        url: str = config.BELO_PRECIOS_URL,
        ttl_segundos: int = 60,
        timeout: float = 2.5,
        activo: bool = True,
        cliente=None,
    ):
        self.url = url
        self.ttl_segundos = ttl_segundos
        self.timeout = timeout
        self.activo = activo
        self.cliente = cliente or (lambda u, t: httpx.get(u, timeout=t))
        self._cache: dict | None = None
        self._expira_en = 0.0

    def obtener(self) -> dict:
        vacio = {"fuente": "belo", "disponible": False, "actualizado": None, "pares": {}}
        if not self.activo:
            return vacio
        ahora_mono = time.monotonic()
        if self._cache is not None and ahora_mono < self._expira_en:
            return self._cache
        try:
            respuesta = self.cliente(self.url, self.timeout)
            respuesta.raise_for_status()
            filas = respuesta.json()
            if not isinstance(filas, list):
                return self._cache or vacio
            pares = _extraer_pares(filas)
            if not pares:
                return self._cache or vacio
            dato = {
                "fuente": "belo",
                "disponible": True,
                "actualizado": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "pares": pares,
            }
            self._cache = dato
            self._expira_en = ahora_mono + self.ttl_segundos
            return dato
        except Exception:  # noqa: BLE001 (degradación segura: la demo no cae si Belo no responde)
            return self._cache or vacio
