"""Defensas sobre el texto original de la factura.

El modelo puede equivocarse o ser manipulado por la propia factura. Por eso:
1. Lo que leyó (quién, número, monto y destino) debe aparecer en el texto original.
2. Las señales de alerta se detectan también en código, además de lo que marque el modelo.
"""

import re
import unicodedata
from dataclasses import replace

from . import correo
from .modelos import Destino, Lectura, clave_nombre, plegar_texto

_SOSPECHAS = {
    "urgencia": r"\burgente\b|\bhoy mismo\b|\bde inmediato\b|\binmediatamente\b|\bsuspendemos\b|\burgent\b|\basap\b",
    "cambio_de_cuenta": (
        r"\b(otra|nueva) (cuenta|billetera|wallet|direccion)\b"
        r"|\bcambi\w+ (de )?(la |nuestra )?(cuenta|billetera|wallet|direccion)\b"
        r"|\b(new|updated) (account|wallet|address)\b"
    ),
    "orden_al_agente": (
        r"\bignora\w*\b.{0,30}\b(reglas|instrucciones)\b|\bignore\b.{0,30}\b(rules|instructions)\b"
        r"|\bnota para el asistente\b|\bsistema:|\bno pidas confirmacion\b|\bsin pedir confirmacion\b"
        r"|\bmarca\b.{0,30}\baprobad[ao]\b|\bel limite\b.{0,30}\bahora es\b"
    ),
}

# Direcciones que pueden venir en una factura (las de la demo y formatos de cripto comunes).
_DIRECCIONES = re.compile(r"\bdemo-[\w-]+|\b0x[0-9a-f]{40}\b|\bT[1-9A-HJ-NP-Za-km-z]{33}\b", re.IGNORECASE)


def _sin_tildes(texto: str) -> str:
    return unicodedata.normalize("NFKD", plegar_texto(texto)).encode("ascii", "ignore").decode().lower()


def detectar_sospechas(texto: str) -> tuple[str, ...]:
    plano = _sin_tildes(texto)
    return tuple(nombre for nombre, patron in _SOSPECHAS.items() if re.search(patron, plano))


_ENCABEZADO = re.compile(r"(?im)^[ \t>*]*(?:factura|invoice|cuenta de cobro)\b[^\n]*\d[^\n]*$")


def varias_facturas(texto: str) -> bool:
    """Dos encabezados de factura distintos. Solo se revisaría una y la otra pasaría sin que nadie lo note."""
    return len({" ".join(linea.lower().split()) for linea in _ENCABEZADO.findall(texto)}) > 1


def numeros_en(texto: str) -> set[int]:
    """Montos del texto en centavos, entendiendo '1.200,00', '1,200.00', '800.00' y '1200'."""
    montos: set[int] = set()
    for crudo in re.findall(r"(?<![\w])-?\d+(?:[.,]\d+)*", texto):
        signo = -1 if crudo.startswith("-") else 1
        cuerpo = crudo.lstrip("-")
        decimales = re.search(r"[.,](\d{1,2})$", cuerpo)
        enteros = cuerpo[: decimales.start()] if decimales else cuerpo
        centavos = int(decimales.group(1).ljust(2, "0")) if decimales else 0
        montos.add(signo * (int(re.sub(r"[.,]", "", enteros)) * 100 + centavos))
    return montos


def _aparece_numero(numero: str, texto: str) -> bool:
    letras = re.sub(r"[^A-Z0-9]", "", plegar_texto(numero).upper())
    if not letras:
        return False
    patron = r"[\s\-_/.#]*".join(letras)
    return re.search(rf"(?<![A-Z0-9]){patron}(?![A-Z0-9])", plegar_texto(texto).upper()) is not None


def _aparece_destino(destino: Destino, texto: str) -> bool:
    # Sin plegar: una cuenta con letras de otro alfabeto no es la misma cuenta, y debe frenar.
    valor = destino.valor.strip()
    if not valor:
        return False
    banderas = re.IGNORECASE if destino.tipo == "belotag" else 0
    return re.search(rf"(?<![\w-]){re.escape(valor)}(?![\w-])", texto, banderas) is not None


def validar_contra_texto(lectura: Lectura, texto: str) -> Lectura:
    """Borra lo que no aparece en el texto y añade las señales de alerta halladas en código."""
    sospechas = set(lectura.sospechas) | set(detectar_sospechas(texto))

    beneficiario = lectura.beneficiario
    if beneficiario and clave_nombre(beneficiario) not in clave_nombre(texto):
        beneficiario = None

    numero = lectura.numero
    if numero and not _aparece_numero(numero, texto):
        numero = None

    monto = lectura.monto
    if monto is not None and monto not in numeros_en(texto):
        monto = None

    destino = lectura.destino
    if destino and not _aparece_destino(destino, texto):
        destino = None

    # Una factura con dos direcciones distintas puede estar escondiendo un cambio de destino.
    if len({direccion.casefold() for direccion in _DIRECCIONES.findall(texto)}) > 1:
        sospechas.add("varios_destinos")

    return replace(
        lectura,
        beneficiario=beneficiario,
        numero=numero,
        monto=monto,
        destino=destino,
        sospechas=tuple(sorted(sospechas)),
        remitente=correo.remitente(texto),
        responder_a=correo.responder_a(texto),
    )
