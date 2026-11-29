"""Conexión: SQLite al programar, PostgreSQL (Supabase, pooler en modo sesión) en la nube."""

from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.orm import Session, sessionmaker

from .modelos import Base

# Columnas añadidas después de la primera versión: se crean en bases que ya existían.
_COLUMNAS_NUEVAS = {
    "eventos": {"hash_previo": 64, "hash_actual": 64},
    "beneficiarios": {"dominio_correo": 253},
    "facturas": {"remitente": 320, "responder_a": 320},
}


def _asegurar_columnas(motor) -> None:
    inspector = inspect(motor)
    for tabla, columnas in _COLUMNAS_NUEVAS.items():
        presentes = {col["name"] for col in inspector.get_columns(tabla)}
        with motor.begin() as conexion:
            for nombre, largo in columnas.items():
                if nombre not in presentes:
                    conexion.execute(
                        text(f"ALTER TABLE {tabla} ADD COLUMN {nombre} VARCHAR({largo}) NOT NULL DEFAULT ''")
                    )
    demos_cols = {col["name"] for col in inspector.get_columns("demos")}
    if "plan_configurado" not in demos_cols:
        with motor.begin() as conexion:
            conexion.execute(
                text("ALTER TABLE demos ADD COLUMN plan_configurado BOOLEAN NOT NULL DEFAULT FALSE")
            )


def crear_fabrica(url: str) -> sessionmaker[Session]:
    if url.startswith("postgresql://"):
        url = url.replace("postgresql://", "postgresql+psycopg://", 1)
    es_sqlite = url.startswith("sqlite")
    opciones = {"connect_args": {"check_same_thread": False, "timeout": 15}} if es_sqlite else {"pool_size": 5}
    motor = create_engine(url, pool_pre_ping=True, **opciones)

    if es_sqlite:
        event.listen(motor, "connect", lambda conexion, _: conexion.execute("PRAGMA foreign_keys=ON"))

    Base.metadata.create_all(motor)
    _asegurar_columnas(motor)

    if not es_sqlite:
        # Seguridad por filas sin políticas: la Data API de Supabase no puede leer nada.
        # El servidor entra como dueño de las tablas y no se ve afectado.
        with motor.begin() as conexion:
            for tabla in Base.metadata.sorted_tables:
                conexion.execute(text(f'ALTER TABLE "{tabla.name}" ENABLE ROW LEVEL SECURITY'))

    return sessionmaker(motor, expire_on_commit=False)
