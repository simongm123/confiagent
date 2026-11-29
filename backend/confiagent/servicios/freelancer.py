"""Workflow del freelancer: onboarding determinista, cobros por fecha, metas y conversión COP -> USDT."""

from datetime import date

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from .. import datos_demo
from ..db.modelos import Beneficiario, Demo, GastoRecurrente, MetaAhorro, ProyectoFreelancer
from ..dominio.dinero import a_centavos, a_texto, formato
from ..dominio.modelos import clave_nombre
from ..dominio.plan_freelancer import (
    GastoFijo,
    Meta,
    Proyecto,
    convertir_cop_a_usdt,
    estado_cobro,
    reparto_ahorro,
    resumen_plan,
)
from . import auditoria, consultas, proponer

_TASA_COP_RESPALDO = "3520.00"


def _cargar_filas(sesion: Session, demo_id: str):
    proyectos_db = list(
        sesion.scalars(
            select(ProyectoFreelancer)
            .where(ProyectoFreelancer.demo_id == demo_id)
            .order_by(ProyectoFreelancer.fecha_cobro.asc(), ProyectoFreelancer.id.asc())
        )
    )
    gastos_db = list(
        sesion.scalars(
            select(GastoRecurrente)
            .where(GastoRecurrente.demo_id == demo_id)
            .order_by(GastoRecurrente.dia_mes.asc(), GastoRecurrente.id.asc())
        )
    )
    metas_db = list(
        sesion.scalars(
            select(MetaAhorro).where(MetaAhorro.demo_id == demo_id).order_by(MetaAhorro.id.asc())
        )
    )
    return proyectos_db, gastos_db, metas_db


def _a_dominio(proyectos_db, gastos_db, metas_db):
    proyectos = tuple(
        Proyecto(p.id, p.cliente, p.nombre, p.monto, p.fecha_cobro, p.estado) for p in proyectos_db
    )
    gastos = tuple(
        GastoFijo(g.id, g.nombre, g.monto, g.dia_mes, g.destino_tipo, g.destino_valor) for g in gastos_db
    )
    metas = tuple(Meta(m.id, m.nombre, m.objetivo, m.ahorrado, m.porcentaje_ingreso) for m in metas_db)
    return proyectos, gastos, metas


def leer_plan(sesion: Session, demo_id: str, precios_belo, fuente_saldo) -> dict:
    demo = sesion.get(Demo, demo_id)
    hoy = datos_demo.hoy()
    actual = consultas.contexto(sesion, demo_id)
    pendiente = consultas.por_pagar(sesion, demo_id)
    info_saldo = fuente_saldo.leer(actual.saldo)

    proyectos_db, gastos_db, metas_db = _cargar_filas(sesion, demo_id)
    proyectos, gastos, metas = _a_dominio(proyectos_db, gastos_db, metas_db)
    totales = resumen_plan(proyectos, gastos, metas, info_saldo["saldo"], pendiente, hoy)

    precios = precios_belo.obtener()
    par_cop = precios.get("pares", {}).get("COP") if precios.get("disponible") else None

    proyectos_json = []
    for p in proyectos:
        estado_fecha, dias = estado_cobro(p, hoy)
        proyectos_json.append(
            {
                "id": p.id,
                "cliente": p.cliente,
                "nombre": p.nombre,
                "monto": a_texto(p.monto),
                "fecha_cobro": p.fecha_cobro.isoformat(),
                "estado": p.estado,
                "estado_fecha": estado_fecha,
                "dias": dias,
            }
        )

    return {
        "configurado": bool(demo and demo.plan_configurado),
        "hoy": hoy.isoformat(),
        "saldo": a_texto(info_saldo["saldo"]),
        "origen_saldo": info_saldo["origen"],
        "nota_saldo": info_saldo["nota"],
        "tasa_cop": par_cop,
        "resumen": {
            "por_cobrar": a_texto(totales["por_cobrar"]),
            "vencido": a_texto(totales["vencido"]),
            "cantidad_vencidos": totales["cantidad_vencidos"],
            "gastos_fijos": a_texto(totales["gastos_fijos"]),
            "ahorro_acumulado": a_texto(totales["ahorro_acumulado"]),
            "ahorro_objetivo": a_texto(totales["ahorro_objetivo"]),
            "libre_real": a_texto(totales["libre_real"]),
        },
        "proyectos": proyectos_json,
        "gastos": [
            {
                "id": g.id,
                "nombre": g.nombre,
                "monto": a_texto(g.monto),
                "dia_mes": g.dia_mes,
                "destino_tipo": g.destino_tipo,
                "destino_valor": g.destino_valor,
            }
            for g in gastos
        ],
        "metas": [
            {
                "id": m.id,
                "nombre": m.nombre,
                "objetivo": a_texto(m.objetivo),
                "ahorrado": a_texto(m.ahorrado),
                "porcentaje_ingreso": m.porcentaje_ingreso,
            }
            for m in metas
        ],
    }


def guardar_plan(
    sesion: Session,
    demo_id: str,
    proyectos: list[dict],
    gastos: list[dict],
    metas: list[dict],
) -> None:
    """Guarda en BD la configuración determinista del freelancer y registra sus beneficiarios fijos."""
    for modelo in (ProyectoFreelancer, GastoRecurrente, MetaAhorro):
        sesion.execute(delete(modelo).where(modelo.demo_id == demo_id))

    for p in proyectos:
        monto = a_centavos(p["monto"])
        if monto is None or monto <= 0:
            raise ValueError(f"Monto inválido en proyecto {p['nombre']}.")
        sesion.add(
            ProyectoFreelancer(
                demo_id=demo_id,
                cliente=p["cliente"].strip(),
                nombre=p["nombre"].strip(),
                monto=monto,
                fecha_cobro=date.fromisoformat(p["fecha_cobro"]),
                estado=p.get("estado", "pendiente"),
            )
        )

    existentes = {
        b.clave
        for b in sesion.scalars(select(Beneficiario).where(Beneficiario.demo_id == demo_id))
    }
    for g in gastos:
        monto = a_centavos(g["monto"])
        if monto is None or monto <= 0:
            raise ValueError(f"Monto inválido en gasto {g['nombre']}.")
        nombre = g["nombre"].strip()
        destino_tipo = (g.get("destino_tipo") or "belotag").strip()
        destino_valor = (g.get("destino_valor") or "").strip()
        sesion.add(
            GastoRecurrente(
                demo_id=demo_id,
                nombre=nombre,
                monto=monto,
                dia_mes=int(g.get("dia_mes", 1)),
                destino_tipo=destino_tipo,
                destino_valor=destino_valor,
            )
        )
        clave = clave_nombre(nombre)
        if destino_valor and clave not in existentes:
            existentes.add(clave)
            sesion.add(
                Beneficiario(
                    demo_id=demo_id,
                    clave=clave,
                    nombre=nombre,
                    destino_tipo=destino_tipo,
                    destino_valor=destino_valor,
                )
            )

    for m in metas:
        objetivo = a_centavos(m["objetivo"])
        ahorrado = a_centavos(m.get("ahorrado") or "0.00")
        if objetivo is None or objetivo <= 0 or ahorrado is None or ahorrado < 0:
            raise ValueError(f"Monto inválido en meta {m['nombre']}.")
        sesion.add(
            MetaAhorro(
                demo_id=demo_id,
                nombre=m["nombre"].strip(),
                objetivo=objetivo,
                ahorrado=ahorrado,
                porcentaje_ingreso=int(m.get("porcentaje_ingreso", 10)),
            )
        )

    demo = sesion.get(Demo, demo_id)
    if demo is not None:
        demo.plan_configurado = True

    auditoria.registrar(
        sesion,
        demo_id,
        "plan_freelancer",
        f"Plan guardado: {len(proyectos)} proyectos, {len(gastos)} gastos fijos, {len(metas)} metas.",
    )
    sesion.commit()


def _detalle_ahorro(monto_usdt: int, metas: tuple[Meta, ...]) -> tuple[list[dict], str]:
    aportes = reparto_ahorro(monto_usdt, metas)
    if not aportes:
        return [], ""
    partes = ", ".join(f"{formato(a['monto'])} a {a['nombre']} ({a['porcentaje']} %)" for a in aportes)
    return aportes, f" Apartado sugerido: {partes}."


def proponer_ingreso_cop(
    sesion: Session,
    demo_id: str,
    monto_cop: int,
    contraparte: str,
    precios_belo,
    proyecto_id: int | None = None,
) -> dict:
    precios = precios_belo.obtener()
    par_cop = precios.get("pares", {}).get("COP") if precios.get("disponible") else None
    tasa = par_cop["ask"] if par_cop else _TASA_COP_RESPALDO
    fuente_tasa = "Belo en vivo" if par_cop else "referencia"

    monto_usdt = convertir_cop_a_usdt(monto_cop, tasa)
    if monto_usdt is None:
        raise ValueError("El monto en pesos debe ser mayor que cero.")

    _, _, metas_db = _cargar_filas(sesion, demo_id)
    _, _, metas = _a_dominio([], [], metas_db)
    aportes, texto_ahorro = _detalle_ahorro(monto_usdt, metas)
    extra = {
        "monto_cop": monto_cop,
        "tasa_cop": tasa,
        "aportes_metas": aportes,
        **({"proyecto_id": proyecto_id} if proyecto_id is not None else {}),
    }
    cop_fmt = f"{monto_cop:,}".replace(",", ".")
    texto = (
        f"Registrar ingreso de {cop_fmt} COP ≈ {formato(monto_usdt)} "
        f"(tasa {fuente_tasa}: {tasa} COP/USDT) de {contraparte.strip() or 'Cliente'}.{texto_ahorro}"
    )
    return proponer.proponer_ingreso(sesion, demo_id, monto_usdt, contraparte, extra=extra, texto=texto)


def proponer_cobro_proyecto(sesion: Session, demo_id: str, proyecto_id: int) -> dict:
    proyecto = sesion.get(ProyectoFreelancer, proyecto_id)
    if proyecto is None or proyecto.demo_id != demo_id:
        raise ValueError("No encontré ese proyecto.")
    if proyecto.estado == "cobrado":
        raise ValueError("Ese proyecto ya está marcado como cobrado.")

    _, _, metas_db = _cargar_filas(sesion, demo_id)
    _, _, metas = _a_dominio([], [], metas_db)
    aportes, texto_ahorro = _detalle_ahorro(proyecto.monto, metas)
    extra = {"proyecto_id": proyecto.id, "aportes_metas": aportes}
    texto = (
        f"Registrar cobro de {formato(proyecto.monto)} por «{proyecto.nombre}» "
        f"({proyecto.cliente}).{texto_ahorro}"
    )
    return proponer.proponer_ingreso(
        sesion, demo_id, proyecto.monto, proyecto.cliente, extra=extra, texto=texto
    )


def resumen_texto(sesion: Session, demo_id: str) -> str:
    """Resumen en lenguaje simple para la herramienta de solo lectura del agente freelancer."""
    hoy = datos_demo.hoy()
    actual = consultas.contexto(sesion, demo_id)
    pendiente = consultas.por_pagar(sesion, demo_id)
    proyectos_db, gastos_db, metas_db = _cargar_filas(sesion, demo_id)
    proyectos, gastos, metas = _a_dominio(proyectos_db, gastos_db, metas_db)
    totales = resumen_plan(proyectos, gastos, metas, actual.saldo, pendiente, hoy)

    vencidos = [p for p in proyectos if estado_cobro(p, hoy)[0] == "vencido"]
    cobra_hoy = [p for p in proyectos if estado_cobro(p, hoy)[0] == "hoy"]
    avisos = []
    if vencidos:
        detalle_v = ", ".join(f"{p.cliente} ({formato(p.monto)}, vencido hace {estado_cobro(p, hoy)[1]} d)" for p in vencidos)
        avisos.append(f"Cobros vencidos: {detalle_v}.")
    if cobra_hoy:
        detalle_h = ", ".join(f"{p.cliente} ({formato(p.monto)})" for p in cobra_hoy)
        avisos.append(f"Cobros para hoy: {detalle_h}.")
    if not avisos:
        avisos.append("No tienes cobros vencidos ni programados para hoy.")

    metas_txt = (
        ", ".join(f"{m.nombre}: {formato(m.ahorrado)} / {formato(m.objetivo)}" for m in metas)
        if metas
        else "sin metas definidas"
    )
    return (
        f"Por cobrar: {formato(totales['por_cobrar'])}. "
        f"Gastos fijos: {formato(totales['gastos_fijos'])}. "
        f"Libre tras fijos: {formato(totales['libre_real'])}. "
        + " ".join(avisos)
        + f" Metas: {metas_txt}."
    )
