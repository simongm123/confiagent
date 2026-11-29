"""La segunda lectura: solo cuando la primera trae datos que no están en el documento."""

import asyncio

from confiagent import datos_demo
from confiagent.agentes.lector import Lector
from confiagent.dominio.modelos import Lectura

CASO = datos_demo.caso("C01")
BUENA = datos_demo.a_lectura(CASO["extraccion_esperada"])
ROTA = Lectura("Laura M&eacuten", BUENA.numero, BUENA.monto, BUENA.moneda, BUENA.destino)


def leer(*respuestas):
    cola, llamadas = list(respuestas), []

    class Falso(Lector):
        def __init__(self):
            pass

        async def _leer_una_vez(self, demo_id, texto):
            llamadas.append(texto)
            return cola.pop(0)

    return asyncio.run(Falso().leer("demo", CASO["texto"])), len(llamadas)


def test_una_lectura_buena_no_se_repite():
    assert leer(BUENA) == (BUENA, 1)


def test_un_nombre_mal_escrito_se_lee_de_nuevo_una_sola_vez():
    assert leer(ROTA, BUENA) == (BUENA, 2)
    assert leer(ROTA, ROTA) == (ROTA, 2)  # la validación posterior lo sigue frenando
