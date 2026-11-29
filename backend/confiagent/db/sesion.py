"""Conexión: SQLite al programar, PostgreSQL (Supabase, pooler en modo sesión) en la nube."""

from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.orm import Session, sessionmaker

from .modelos import Base


def _asegurar_columnas_eventos(motor) -> None:
    columnas = {col["name"] for col in inspect(motor).get_columns("eventos")}
    faltantes = [c for c in ("hash_previo", "hash_actual") if c not in columnas]
    if not faltantes:
        return
    with motor.begin() as conexion:
        for col in faltantes:
            conexion.execute(text(f"ALTER TABLE eventos ADD COLUMN {col} VARCHAR(64) NOT NULL DEFAULT ''"))


def crear_fabrica(url: str) -> sessionmaker[Session]:
    if url.startswith("postgresql://"):
        url = url.replace("postgresql://", "postgresql+psycopg://", 1)
    es_sqlite = url.startswith("sqlite")
    opciones = {"connect_args": {"check_same_thread": False, "timeout": 15}} if es_sqlite else {"pool_size": 5}
    motor = create_engine(url, pool_pre_ping=True, **opciones)

    if es_sqlite:
        event.listen(motor, "connect", lambda conexion, _: conexion.execute("PRAGMA foreign_keys=ON"))

    Base.metadata.create_all(motor)
    _asegurar_columnas_eventos(motor)

    if not es_sqlite:
        # Seguridad por filas sin políticas: la Data API de Supabase no puede leer nada.
        # El servidor entra como dueño de las tablas y no se ve afectado.
        with motor.begin() as conexion:
            for tabla in Base.metadata.sorted_tables:
                conexion.execute(text(f'ALTER TABLE "{tabla.name}" ENABLE ROW LEVEL SECURITY'))

    return sessionmaker(motor, expire_on_commit=False)
