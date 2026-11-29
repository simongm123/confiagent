"""Reglas puras y cálculos deterministas del plan financiero del freelancer.

Sin base de datos, web ni IA. Todos los montos están en centavos enteros de USDT,
excepto `monto_cop` que entra en pesos colombianos enteros.
"""

from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation


@dataclass(frozen=True)
class Proyecto:
    id: int
    cliente: str
    nombre: str
    monto: int
    fecha_cobro: date
    estado: str


@dataclass(frozen=True)
class GastoFijo:
    id: int
    nombre: str
    monto: int
    dia_mes: int
    destino_tipo: str
    destino_valor: str


@dataclass(frozen=True)
class Meta:
    id: int
    nombre: str
    objetivo: int
    ahorrado: int
    porcentaje_ingreso: int


def estado_cobro(proyecto: Proyecto, hoy: date) -> tuple[str, int]:
    """Clasifica el cobro según la fecha de hoy: (estado_fecha, dias_diferencia)."""
    if proyecto.estado == "cobrado":
        return "cobrado", 0
    if proyecto.fecha_cobro < hoy:
        return "vencido", (hoy - proyecto.fecha_cobro).days
    if proyecto.fecha_cobro == hoy:
        return "hoy", 0
    dias = (proyecto.fecha_cobro - hoy).days
    if dias <= 7:
        return "proximo", dias
    return "al_dia", dias


def convertir_cop_a_usdt(monto_cop: int, tasa_cop_por_usdt: str) -> int | None:
    """Convierte pesos colombianos enteros a centavos de USDT usando `Decimal`."""
    if monto_cop <= 0:
        return None
    try:
        tasa = Decimal(str(tasa_cop_por_usdt))
    except (InvalidOperation, ValueError):
        return None
    if tasa <= 0:
        return None
    centavos = int(((Decimal(monto_cop) / tasa) * 100).quantize(Decimal(1), rounding=ROUND_HALF_UP))
    return max(centavos, 1)


def reparto_ahorro(monto_usdt: int, metas: tuple[Meta, ...]) -> list[dict]:
    """Calcula cuánto apartar de un ingreso a cada meta sin superar el 100 % del ingreso."""
    if monto_usdt <= 0:
        return []
    acumulado = 0
    aportes: list[dict] = []
    for meta in metas:
        if meta.porcentaje_ingreso <= 0:
            continue
        deseado = (monto_usdt * meta.porcentaje_ingreso) // 100
        aporte = min(monto_usdt - acumulado, deseado)
        if aporte <= 0:
            continue
        acumulado += aporte
        aportes.append(
            {
                "meta_id": meta.id,
                "nombre": meta.nombre,
                "porcentaje": meta.porcentaje_ingreso,
                "monto": aporte,
            }
        )
    return aportes


def resumen_plan(
    proyectos: tuple[Proyecto, ...],
    gastos: tuple[GastoFijo, ...],
    metas: tuple[Meta, ...],
    saldo: int,
    por_pagar: int,
    hoy: date,
) -> dict:
    """Totales deterministas para el panel principal del freelancer."""
    por_cobrar = vencido = cantidad_vencidos = 0
    for proyecto in proyectos:
        if proyecto.estado == "cobrado":
            continue
        por_cobrar += proyecto.monto
        estado, _ = estado_cobro(proyecto, hoy)
        if estado == "vencido":
            vencido += proyecto.monto
            cantidad_vencidos += 1

    gastos_fijos = sum(g.monto for g in gastos)
    ahorro_acumulado = sum(m.ahorrado for m in metas)
    ahorro_objetivo = sum(m.objetivo for m in metas)
    return {
        "por_cobrar": por_cobrar,
        "vencido": vencido,
        "cantidad_vencidos": cantidad_vencidos,
        "gastos_fijos": gastos_fijos,
        "ahorro_acumulado": ahorro_acumulado,
        "ahorro_objetivo": ahorro_objetivo,
        "libre_real": saldo - por_pagar - gastos_fijos,
    }
