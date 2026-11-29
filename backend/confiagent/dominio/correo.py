"""Señales de suplantación en un correo de cobro pegado como texto. Todo en código: la IA no opina.

Límite: las cabeceras pegadas no están autenticadas (no hay SPF ni DKIM). Una señal obliga a verificar;
no ver ninguna señal no demuestra que el correo sea auténtico.
"""

import re
import unicodedata
from collections.abc import Iterable

from .modelos import plegar_texto

_DIRECCION = r"[^\s<>()\[\],;:\"']+@[^\s<>()\[\],;:\"'@]+\.[^\s<>()\[\],;:\"'@.]+"


def _cabecera(nombres: str) -> re.Pattern[str]:
    return re.compile(
        rf"^[ \t>*]*(?:{nombres})[ \t]*:[^\n]*?({_DIRECCION})", re.IGNORECASE | re.MULTILINE
    )


_REMITENTE = _cabecera("de|from")
_RESPONDER = _cabecera(r"responder[ \t-]?a|reply-to")


def remitente(texto: str) -> str | None:
    hallado = _REMITENTE.search(texto)
    return hallado.group(1) if hallado else None


def responder_a(texto: str) -> str | None:
    hallado = _RESPONDER.search(texto)
    return hallado.group(1) if hallado else None


def dominio(direccion: str) -> str:
    return direccion.rsplit("@", 1)[-1].strip(".").casefold()


def es_el_mismo(origen: str, registrado: str) -> bool:
    """El dominio registrado o un subdominio suyo."""
    return origen == registrado or origen.endswith("." + registrado)


def _esqueleto(origen: str) -> str:
    """Primera parte del dominio como la vería una persona con prisa: 'rn' parece 'm', '1' parece 'l'."""
    etiqueta = unicodedata.normalize("NFKD", plegar_texto(origen.split(".")[0]))
    plano = etiqueta.encode("ascii", "ignore").decode().lower()
    return plano.replace("rn", "m").replace("0", "o").replace("1", "l").replace("-", "").replace("_", "")


def _distancia(a: str, b: str) -> int:
    """Letras que hay que cambiar, quitar o poner para pasar de una palabra a otra."""
    fila = list(range(len(b) + 1))
    for i, letra in enumerate(a, 1):
        diagonal, fila[0] = fila[0], i
        for j, otra in enumerate(b, 1):
            diagonal, fila[j] = fila[j], min(fila[j] + 1, fila[j - 1] + 1, diagonal + (letra != otra))
    return fila[-1]


def imita_a(origen: str, registrados: Iterable[str]) -> str | None:
    """El dominio conocido al que `origen` se parece sin serlo."""
    registrados = list(registrados)
    if any(es_el_mismo(origen, conocido) for conocido in registrados):
        return None
    propio = _esqueleto(origen)
    for conocido in registrados:
        otro = _esqueleto(conocido)
        margen = 2 if len(otro) >= 10 else 1 if len(otro) >= 5 else 0
        if propio == otro or (len(otro) >= 6 and otro in propio) or _distancia(propio, otro) <= margen:
            return conocido
    return None
