"""Mide con Gemini real los 23 textos: ¿lee bien la factura y llega a la decisión esperada?

Uso (desde backend/, con GOOGLE_API_KEY en .env): .venv/bin/python evaluar_lectura.py [C01 C08 ...]
"""

import asyncio
import os
import re
import sys

from confiagent import config, datos_demo
from confiagent.agentes.lector import Lector
from confiagent.dominio.juez import evaluar
from confiagent.dominio.modelos import clave_nombre, clave_numero
from confiagent.dominio.texto import validar_contra_texto
from confiagent.observabilidad.tokens import costo_usd
from tests.test_casos import ajustar, contexto_base

USO = {"entrada": 0, "salida": 0}


def contar(callback_context, llm_response):
    uso = llm_response.usage_metadata
    if uso:
        USO["entrada"] += uso.prompt_token_count or 0
        USO["salida"] += (uso.candidates_token_count or 0) + (uso.thoughts_token_count or 0)


def campos_distintos(leida, esperada) -> list[str]:
    distintos = []
    if clave_nombre(leida.beneficiario or "") != clave_nombre(esperada.beneficiario or ""):
        distintos.append(f"beneficiario={leida.beneficiario!r}")
    if clave_numero(leida.numero or "") != clave_numero(esperada.numero or ""):
        distintos.append(f"numero={leida.numero!r}")
    if leida.monto != esperada.monto:
        distintos.append(f"monto={leida.monto}")
    if leida.destino != esperada.destino:
        distintos.append(f"destino={leida.destino}")
    return distintos


LIMITES_VISTOS: set[tuple[str, str]] = set()


async def leer_con_espera(lector: Lector, texto: str):
    """El nivel gratuito limita las peticiones: ante un 429 espera y reintenta."""
    for intento in range(5):
        try:
            return await lector.leer("evaluacion", texto)
        except Exception as error:
            detalle = str(error)
            if "RESOURCE_EXHAUSTED" not in detalle or intento == 4:
                raise
            cuotas = re.findall(r"'quotaId': '([^']+)'.*?'quotaValue': '([^']+)'", detalle, re.DOTALL)
            for cuota in set(cuotas) - LIMITES_VISTOS:
                LIMITES_VISTOS.add(cuota)
                print(f"Límite alcanzado: {cuota[0]} = {cuota[1]}", flush=True)
            espera = re.search(r"'retryDelay': '(\d+)", detalle)
            await asyncio.sleep(int(espera.group(1)) + 2 if espera else 30)


async def main(argumentos: list[str]) -> int:
    if not os.getenv("GOOGLE_API_KEY"):
        print("Falta GOOGLE_API_KEY en backend/.env")
        return 2
    usar_holdout = "--holdout" in argumentos
    elegidos = [arg for arg in argumentos if arg != "--holdout"]
    fuente = datos_demo.holdout() if usar_holdout else datos_demo.casos()
    lector = Lector(config.MODELO, contar)
    casos = [c for c in fuente if not elegidos or c["id"] in elegidos]
    decisiones = lecturas = 0
    for caso in casos:
        contexto = ajustar(contexto_base(), caso["ajustes_al_estado_base"])
        esperada = datos_demo.a_lectura(caso["extraccion_esperada"])
        try:
            leida = validar_contra_texto(await leer_con_espera(lector, caso["texto"]), caso["texto"])
        except Exception as error:  # noqa: BLE001 (un caso que falla no detiene la evaluación)
            print(f"{caso['id']} ERROR {type(error).__name__}: {str(error)[:200]}")
            continue
        veredicto = evaluar(leida, contexto)
        bien = veredicto.estado == caso["esperado"]["estado"] and sorted(veredicto.motivos) == sorted(
            caso["esperado"]["motivos"]
        )
        # Si faltan datos, basta con frenar: no se comparan campo por campo.
        distintos = [] if "DATOS_INCOMPLETOS" in caso["esperado"]["motivos"] else campos_distintos(leida, esperada)
        decisiones += bien
        lecturas += not distintos
        if not bien or distintos:
            print(
                f"{caso['id']} decisión={'ok' if bien else 'MAL'} {veredicto.estado} "
                f"{list(map(str, veredicto.motivos))} {' '.join(distintos)}"
            )
    print(f"\nModelo: {config.MODELO}")
    print(f"Decisión correcta: {decisiones} de {len(casos)} | Lectura exacta: {lecturas} de {len(casos)}")
    print(f"Tokens: {USO['entrada']} entrada, {USO['salida']} salida | US${costo_usd(**USO):.4f}")
    return 0 if decisiones == len(casos) else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main(sys.argv[1:])))
