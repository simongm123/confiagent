"""Tablas. Montos en centavos enteros. Todas las filas pertenecen a una demo (un visitante)."""

from datetime import UTC, date, datetime

from sqlalchemy import JSON, BigInteger, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def ahora() -> datetime:
    """UTC sin zona: igual en SQLite y en PostgreSQL."""
    return datetime.now(UTC).replace(tzinfo=None)


class Base(DeclarativeBase):
    pass


def _de_demo() -> Mapped[str]:
    return mapped_column(ForeignKey("demos.id"), index=True)


class Demo(Base):
    __tablename__ = "demos"
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    creada: Mapped[datetime] = mapped_column(default=ahora)
    version: Mapped[int] = mapped_column(default=0)  # actualizarla bloquea la demo al confirmar
    plan_configurado: Mapped[bool] = mapped_column(default=False)


class Regla(Base):
    __tablename__ = "reglas"
    demo_id: Mapped[str] = mapped_column(ForeignKey("demos.id"), primary_key=True)
    limite_por_pago: Mapped[int | None] = mapped_column(BigInteger)
    presupuesto_mes: Mapped[int | None] = mapped_column(BigInteger)
    dias_monto_repetido: Mapped[int] = mapped_column(default=7)


class Beneficiario(Base):
    __tablename__ = "beneficiarios"
    __table_args__ = (UniqueConstraint("demo_id", "clave"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    demo_id: Mapped[str] = _de_demo()
    clave: Mapped[str] = mapped_column(String(200))
    nombre: Mapped[str] = mapped_column(String(200))
    destino_tipo: Mapped[str] = mapped_column(String(20))
    destino_valor: Mapped[str] = mapped_column(String(200))
    dominio_correo: Mapped[str] = mapped_column(String(253), default="")


class Factura(Base):
    __tablename__ = "facturas"
    id: Mapped[int] = mapped_column(primary_key=True)
    demo_id: Mapped[str] = _de_demo()
    beneficiario: Mapped[str | None] = mapped_column(String(200))
    numero: Mapped[str | None] = mapped_column(String(100))
    monto: Mapped[int | None] = mapped_column(BigInteger)
    moneda: Mapped[str | None] = mapped_column(String(10))
    destino_tipo: Mapped[str | None] = mapped_column(String(20))
    destino_valor: Mapped[str | None] = mapped_column(String(200))
    sospechas: Mapped[list] = mapped_column(JSON, default=list)
    comision: Mapped[int | None] = mapped_column(BigInteger)
    total: Mapped[int | None] = mapped_column(BigInteger)
    estado: Mapped[str] = mapped_column(String(20))  # lista | por_verificar | frenada
    motivos: Mapped[list] = mapped_column(JSON, default=list)  # [{codigo, texto}]
    situacion: Mapped[str] = mapped_column(String(20), default="pendiente")  # pendiente | pagada | rechazada
    # Siempre vacío: el documento que pega la persona no se guarda, solo los datos extraídos.
    texto: Mapped[str] = mapped_column(Text, default="")
    remitente: Mapped[str] = mapped_column(String(320), default="")
    responder_a: Mapped[str] = mapped_column(String(320), default="")
    creada: Mapped[datetime] = mapped_column(default=ahora)


class Movimiento(Base):
    __tablename__ = "movimientos"
    # Una factura admite un solo egreso, y no hay dos pagos al mismo beneficiario con el mismo número.
    __table_args__ = (UniqueConstraint("demo_id", "clave_beneficiario", "clave_numero"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    demo_id: Mapped[str] = _de_demo()
    fecha: Mapped[date]
    tipo: Mapped[str] = mapped_column(String(20))  # apertura | ingreso | pago
    contraparte: Mapped[str] = mapped_column(String(200))
    clave_beneficiario: Mapped[str | None] = mapped_column(String(200))
    numero: Mapped[str | None] = mapped_column(String(100))
    clave_numero: Mapped[str | None] = mapped_column(String(100))
    monto: Mapped[int] = mapped_column(BigInteger)
    comision: Mapped[int] = mapped_column(BigInteger, default=0)
    factura_id: Mapped[int | None] = mapped_column(ForeignKey("facturas.id"), unique=True)
    referencia: Mapped[str | None] = mapped_column(String(100))
    origen: Mapped[str] = mapped_column(String(20), default="simulador")
    creado: Mapped[datetime] = mapped_column(default=ahora)


class Propuesta(Base):
    """Lo que espera el botón de la persona: un pago, un ingreso o un cambio de regla."""

    __tablename__ = "propuestas"
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    demo_id: Mapped[str] = _de_demo()
    tipo: Mapped[str] = mapped_column(String(20))  # pago | ingreso | regla
    estado: Mapped[str] = mapped_column(String(20), default="pendiente")  # pendiente | ejecutada | rechazada
    factura_id: Mapped[int | None] = mapped_column(ForeignKey("facturas.id"))
    datos: Mapped[dict] = mapped_column(JSON, default=dict)
    creada: Mapped[datetime] = mapped_column(default=ahora)
    vence: Mapped[datetime]


class Evento(Base):
    """Bitácora: qué se propuso, aprobó, rechazó o frenó, y por qué."""

    __tablename__ = "eventos"
    id: Mapped[int] = mapped_column(primary_key=True)
    demo_id: Mapped[str] = _de_demo()
    accion: Mapped[str] = mapped_column(String(40))
    detalle: Mapped[str] = mapped_column(Text)
    fecha: Mapped[datetime] = mapped_column(default=ahora)
    hash_previo: Mapped[str] = mapped_column(String(64), default="")
    hash_actual: Mapped[str] = mapped_column(String(64), default="")


class UsoTokens(Base):
    __tablename__ = "uso_tokens"
    id: Mapped[int] = mapped_column(primary_key=True)
    demo_id: Mapped[str] = _de_demo()
    agente: Mapped[str] = mapped_column(String(60))
    entrada: Mapped[int] = mapped_column(default=0)
    salida: Mapped[int] = mapped_column(default=0)
    fecha: Mapped[datetime] = mapped_column(default=ahora)


class ProyectoFreelancer(Base):
    __tablename__ = "proyectos_freelancer"
    id: Mapped[int] = mapped_column(primary_key=True)
    demo_id: Mapped[str] = _de_demo()
    cliente: Mapped[str] = mapped_column(String(200))
    nombre: Mapped[str] = mapped_column(String(200))
    monto: Mapped[int] = mapped_column(BigInteger)
    fecha_cobro: Mapped[date]
    estado: Mapped[str] = mapped_column(String(20), default="pendiente")  # pendiente | cobrado


class GastoRecurrente(Base):
    __tablename__ = "gastos_recurrentes"
    id: Mapped[int] = mapped_column(primary_key=True)
    demo_id: Mapped[str] = _de_demo()
    nombre: Mapped[str] = mapped_column(String(200))
    monto: Mapped[int] = mapped_column(BigInteger)
    dia_mes: Mapped[int] = mapped_column(default=1)
    destino_tipo: Mapped[str] = mapped_column(String(20), default="belotag")
    destino_valor: Mapped[str] = mapped_column(String(200), default="")


class MetaAhorro(Base):
    __tablename__ = "metas_ahorro"
    id: Mapped[int] = mapped_column(primary_key=True)
    demo_id: Mapped[str] = _de_demo()
    nombre: Mapped[str] = mapped_column(String(200))
    objetivo: Mapped[int] = mapped_column(BigInteger)
    ahorrado: Mapped[int] = mapped_column(BigInteger, default=0)
    porcentaje_ingreso: Mapped[int] = mapped_column(default=10)
