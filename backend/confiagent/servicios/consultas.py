"""Lecturas. Es lo único que los agentes pueden consultar."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import datos_demo
from ..db.modelos import Beneficiario, Factura, Movimiento, Propuesta, Regla, ahora
from ..dominio.correo import distancia, imita_a
from ..dominio.dinero import a_texto
from ..dominio.modelos import Contexto, Destino, PagoPrevio, Reglas, clave_nombre, clave_numero


def _movimientos(sesion: Session, demo_id: str) -> list[Movimiento]:
    consulta = select(Movimiento).where(Movimiento.demo_id == demo_id)
    return list(sesion.scalars(consulta.order_by(Movimiento.fecha, Movimiento.id)))


def _signo(movimiento: Movimiento) -> int:
    return -(movimiento.monto + movimiento.comision) if movimiento.tipo == "pago" else movimiento.monto


def _beneficiarios(sesion: Session, demo_id: str) -> list[Beneficiario]:
    return list(sesion.scalars(select(Beneficiario).where(Beneficiario.demo_id == demo_id)))


def proveedores(sesion: Session, demo_id: str) -> list[dict]:
    """La libreta de proveedores de confianza, con cuántas veces se le ha pagado a cada uno."""
    pagados = [m.clave_beneficiario for m in _movimientos(sesion, demo_id) if m.tipo == "pago"]
    return [
        {
            "nombre": b.nombre,
            "destino": {"tipo": b.destino_tipo, "valor": b.destino_valor},
            "dominio_correo": b.dominio_correo,
            "pagos": pagados.count(b.clave),
        }
        for b in sorted(_beneficiarios(sesion, demo_id), key=lambda b: b.clave)
    ]


def problema_proveedor(sesion: Session, demo_id: str, nombre: str, dominio: str) -> str | None:
    """Por qué no se puede agregar ese proveedor. Se revisa al proponer y otra vez al confirmar."""
    conocidos = _beneficiarios(sesion, demo_id)
    repetido = next((b for b in conocidos if b.clave == clave_nombre(nombre)), None)
    if repetido:
        return (
            f"{repetido.nombre} ya está en tu libreta. Cambiar su cuenta no se hace desde aquí: "
            "es lo que busca un estafador."
        )
    imitado = imita_a(dominio, [b.dominio_correo for b in conocidos if b.dominio_correo]) if dominio else None
    if imitado:
        return f"El dominio {dominio} se parece a {imitado}, de otro proveedor. Revísalo letra por letra."
    return None


def advertencia_proveedor(sesion: Session, demo_id: str, nombre: str, destino: Destino) -> str:
    """No impide agregarlo, pero la persona lo lee antes de confirmar."""
    clave, avisos = clave_nombre(nombre), []
    for b in _beneficiarios(sesion, demo_id):
        if destino.igual_a(Destino(b.destino_tipo, b.destino_valor)):
            avisos.append(f"Esa cuenta ya la usa {b.nombre}.")
        if b.clave != clave and len(clave) >= 6 and distancia(clave, b.clave) <= 2:
            avisos.append(f"El nombre se parece mucho al de {b.nombre}: así se suplanta a un proveedor.")
    return " ".join(avisos)


def contexto(sesion: Session, demo_id: str) -> Contexto:
    """El saldo no se guarda: se calcula sumando los movimientos."""
    hoy = datos_demo.hoy()
    movimientos = _movimientos(sesion, demo_id)
    pagos = [m for m in movimientos if m.tipo == "pago"]
    reglas = sesion.get(Regla, demo_id)
    beneficiarios = list(sesion.scalars(select(Beneficiario).where(Beneficiario.demo_id == demo_id)))
    return Contexto(
        saldo=sum(_signo(m) for m in movimientos),
        gastado_mes=sum(
            m.monto + m.comision for m in pagos if (m.fecha.year, m.fecha.month) == (hoy.year, hoy.month)
        ),
        reglas=Reglas(reglas.limite_por_pago, reglas.presupuesto_mes, reglas.dias_monto_repetido),
        hoy=hoy,
        beneficiarios={b.clave: Destino(b.destino_tipo, b.destino_valor) for b in beneficiarios},
        dominios={b.clave: b.dominio_correo for b in beneficiarios if b.dominio_correo},
        pagos=tuple(PagoPrevio(m.clave_beneficiario, m.clave_numero, m.monto, m.fecha) for m in pagos),
    )


def por_pagar(sesion: Session, demo_id: str) -> int:
    """Facturas con propuesta pendiente vigente que sí se pueden pagar, sin contar dos veces la misma."""
    consulta = (
        select(Factura)
        .join(Propuesta, Propuesta.factura_id == Factura.id)
        .where(
            Propuesta.demo_id == demo_id,
            Propuesta.tipo == "pago",
            Propuesta.estado == "pendiente",
            Propuesta.vence > ahora(),
            Factura.demo_id == demo_id,
            Factura.situacion == "pendiente",
            Factura.estado != "frenada",
        )
    )
    unicas = {
        (clave_nombre(f.beneficiario or ""), clave_numero(f.numero or "")): f.total or 0
        for f in sesion.scalars(consulta)
    }
    return sum(unicas.values())


def resumen(sesion: Session, demo_id: str, perfil: str = datos_demo.AGENCIA) -> dict:
    actual = contexto(sesion, demo_id)
    pendiente = por_pagar(sesion, demo_id)
    info = datos_demo.escenario(perfil)
    return {
        "fecha": actual.hoy.isoformat(),
        "agencia": info["agencia"],
        "moneda": info["moneda"],
        "saldo": a_texto(actual.saldo),
        "por_pagar": a_texto(pendiente),
        "libre": a_texto(actual.saldo - pendiente),
        "gastado_mes": a_texto(actual.gastado_mes),
        "limite_por_pago": a_texto(actual.reglas.limite_por_pago),
        "presupuesto_mes": a_texto(actual.reglas.presupuesto_mes),
    }


def movimientos(sesion: Session, demo_id: str) -> list[dict]:
    """Tabla de ingresos y egresos, del más reciente al más antiguo, con el saldo tras cada uno."""
    saldo = 0
    filas = []
    for m in _movimientos(sesion, demo_id):
        saldo += _signo(m)
        filas.append(
            {
                "id": m.id,
                "fecha": m.fecha.isoformat(),
                "tipo": m.tipo,
                "contraparte": m.contraparte,
                "numero": m.numero,
                "monto": a_texto(m.monto),
                "comision": a_texto(m.comision),
                "saldo": a_texto(saldo),
                "origen": m.origen,
            }
        )
    return filas[::-1]
