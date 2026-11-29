"""Contador propio de tokens y topes. Las trazas las da ADK."""

from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from .. import config
from ..db.modelos import UsoTokens, ahora


class TopeAlcanzado(Exception):
    pass


def costo_usd(entrada: int, salida: int) -> float:
    return (entrada * config.PRECIO_ENTRADA + salida * config.PRECIO_SALIDA) / 1_000_000


def _sumar(sesion: Session, *condiciones) -> tuple[int, int]:
    consulta = select(
        func.coalesce(func.sum(UsoTokens.entrada), 0), func.coalesce(func.sum(UsoTokens.salida), 0)
    ).where(*condiciones)
    entrada, salida = sesion.execute(consulta).one()
    return int(entrada), int(salida)


def consumo(sesion: Session, demo_id: str) -> dict:
    entrada, salida = _sumar(sesion, UsoTokens.demo_id == demo_id)
    return {
        "entrada": entrada,
        "salida": salida,
        "total": entrada + salida,
        "costo_usd": round(costo_usd(entrada, salida), 6),
        "tope": config.TOPE_TOKENS_DEMO,
    }


def comprobar_topes(sesion: Session, demo_id: str) -> None:
    if consumo(sesion, demo_id)["total"] >= config.TOPE_TOKENS_DEMO:
        raise TopeAlcanzado("Esta demo llegó a su tope de consumo. Usa los botones de ejemplo.")
    if sum(_sumar(sesion, UsoTokens.fecha >= ahora() - timedelta(days=1))) >= config.TOPE_TOKENS_DIA:
        raise TopeAlcanzado("La demo llegó al tope de consumo de hoy. Usa los botones de ejemplo.")


def registrador(fabrica: sessionmaker[Session]):
    """Callback de ADK que anota los tokens de cada llamada al modelo. El visitante es el user_id."""

    def despues_del_modelo(callback_context, llm_response):
        uso = llm_response.usage_metadata
        if uso is None or llm_response.partial:
            return
        with fabrica() as sesion:
            sesion.add(
                UsoTokens(
                    demo_id=callback_context.user_id,
                    agente=callback_context.agent_name,
                    entrada=uso.prompt_token_count or 0,
                    salida=(uso.candidates_token_count or 0) + (uso.thoughts_token_count or 0),
                )
            )
            sesion.commit()

    return despues_del_modelo
