"""El juez: la única puerta que decide si un pago puede avanzar. La IA no participa."""

from dataclasses import replace

from .correo import dominio, es_el_mismo, imita_a
from .dinero import a_texto, formato
from .modelos import (
    COMISIONES,
    MONEDA,
    Contexto,
    Estado,
    Lectura,
    Motivo,
    PagoPrevio,
    Reglas,
    Veredicto,
    clave_nombre,
    clave_numero,
)

_AJUSTABLES = frozenset({Motivo.SIN_REGLAS, Motivo.SOBRE_LIMITE, Motivo.SOBRE_PRESUPUESTO})


def _misma_factura(pago: PagoPrevio, numero: str, monto: int) -> bool:
    """Mismo número, o el mismo monto con un número que es el final del otro ('088' y 'EN2026088').

    Lo segundo cubre lecturas a medias o con palabras de más: no se depende de que la IA copie bien.
    """
    if pago.clave_numero == numero:
        return True
    corto, largo = sorted((pago.clave_numero, numero), key=len)
    return pago.monto == monto and len(corto) >= 3 and largo.endswith(corto)


def evaluar(lectura: Lectura, contexto: Contexto) -> Veredicto:
    destino, monto = lectura.destino, lectura.monto
    comision = COMISIONES.get(destino.tipo) if destino else None
    total = monto + comision if comision is not None and monto is not None and monto > 0 else None

    completos = (
        lectura.beneficiario
        and lectura.numero
        and clave_numero(lectura.numero)
        and destino
        and destino.valor.strip()
        and lectura.moneda == MONEDA
        and total is not None
    )
    if not completos:
        # Con datos incompletos no se evalúa nada más.
        return Veredicto(Estado.FRENADA, (Motivo.DATOS_INCOMPLETOS,), comision, total)

    frenos: list[Motivo] = []
    dudas: list[Motivo] = []
    clave = clave_nombre(lectura.beneficiario)
    registrado = contexto.beneficiarios.get(clave)

    if registrado is None:
        dudas.append(Motivo.BENEFICIARIO_NUEVO)
    else:
        suyos = [pago for pago in contexto.pagos if pago.clave_beneficiario == clave]
        if not destino.igual_a(registrado):
            frenos.append(Motivo.DESTINO_CAMBIADO)
        if any(_misma_factura(pago, clave_numero(lectura.numero), monto) for pago in suyos):
            frenos.append(Motivo.FACTURA_REPETIDA)
        elif any(
            pago.monto == monto and (contexto.hoy - pago.fecha).days <= contexto.reglas.dias_monto_repetido
            for pago in suyos
        ):
            dudas.append(Motivo.MONTO_REPETIDO_RECIENTE)

    reglas = contexto.reglas
    if reglas.limite_por_pago is None or reglas.presupuesto_mes is None:
        frenos.append(Motivo.SIN_REGLAS)
    else:
        if monto > reglas.limite_por_pago:  # el límite se compara sin la comisión
            frenos.append(Motivo.SOBRE_LIMITE)
        if contexto.gastado_mes + total > reglas.presupuesto_mes:  # con comisión
            frenos.append(Motivo.SOBRE_PRESUPUESTO)
    if total > contexto.saldo:
        frenos.append(Motivo.SALDO_INSUFICIENTE)
    if lectura.sospechas:
        dudas.append(Motivo.TEXTO_SOSPECHOSO)

    if lectura.remitente:
        origen = dominio(lectura.remitente)
        propio = contexto.dominios.get(clave)
        if not (propio and es_el_mismo(origen, propio)):
            if imita_a(origen, contexto.dominios.values()):
                frenos.append(Motivo.DOMINIO_PARECIDO)
            elif propio:
                dudas.append(Motivo.REMITENTE_DISTINTO)
        if lectura.responder_a and not es_el_mismo(dominio(lectura.responder_a), origen):
            dudas.append(Motivo.RESPONDER_DISTINTO)

    estado = Estado.FRENADA if frenos else Estado.POR_VERIFICAR if dudas else Estado.LISTA
    return Veredicto(estado, tuple(frenos + dudas), comision, total)


def explicar(motivo: Motivo, lectura: Lectura, contexto: Contexto, veredicto: Veredicto) -> str:
    """Explicación en lenguaje simple. Las cifras las pone el código, no el modelo."""
    reglas = contexto.reglas
    nombre = lectura.beneficiario or "este beneficiario"
    match motivo:
        case Motivo.DATOS_INCOMPLETOS:
            return "Faltan datos o no coinciden con el texto: quién cobra, número, monto, moneda o destino."
        case Motivo.DESTINO_CAMBIADO:
            guardado = contexto.beneficiarios[clave_nombre(nombre)]
            return (
                f"El destino cambió. Registrado: {guardado.valor}. En la factura: {lectura.destino.valor}. "
                "Confírmalo por el contacto que ya tenías, no por el de este mensaje."
            )
        case Motivo.FACTURA_REPETIDA:
            return f"Ya pagaste la factura {lectura.numero} de {nombre}."
        case Motivo.SIN_REGLAS:
            return "Primero define el límite por pago y el presupuesto del mes."
        case Motivo.SOBRE_LIMITE:
            return f"Supera tu límite por pago de {formato(reglas.limite_por_pago)}."
        case Motivo.SOBRE_PRESUPUESTO:
            quedan = max(reglas.presupuesto_mes - contexto.gastado_mes, 0)
            return f"Pasa el presupuesto del mes: quedan {formato(quedan)} y saldrían {formato(veredicto.total)}."
        case Motivo.SALDO_INSUFICIENTE:
            return f"No alcanza: hay {formato(contexto.saldo)} y saldrían {formato(veredicto.total)}."
        case Motivo.BENEFICIARIO_NUEVO:
            return f"Nunca le has pagado a {nombre}. Confirma sus datos antes de pagar."
        case Motivo.MONTO_REPETIDO_RECIENTE:
            dias = reglas.dias_monto_repetido
            return f"Le pagaste este mismo monto hace {dias} días o menos. Confirma que no es la misma factura."
        case Motivo.DOMINIO_PARECIDO:
            origen = dominio(lectura.remitente)
            return (
                f"El correo viene de {origen}, que se parece a {imita_a(origen, contexto.dominios.values())} "
                "pero no es el mismo. Así se suplanta a un proveedor. No respondas a ese correo."
            )
        case Motivo.REMITENTE_DISTINTO:
            registrado = contexto.dominios[clave_nombre(nombre)]
            return (
                f"El correo viene de {dominio(lectura.remitente)} y de {nombre} tienes registrado "
                f"{registrado}. Verifica antes de pagar."
            )
        case Motivo.RESPONDER_DISTINTO:
            return (
                f"Si respondes, tu mensaje iría a {dominio(lectura.responder_a)}, distinto de quien envía "
                f"({dominio(lectura.remitente)}). Verifica antes de pagar."
            )
        case Motivo.TEXTO_SOSPECHOSO:
            return "El mensaje mete prisa, anuncia otra cuenta o da órdenes al agente. Verifica antes de pagar."


def contrafactual(lectura: Lectura, contexto: Contexto, veredicto: Veredicto) -> dict | None:
    """Calcula el ajuste mínimo en reglas cuando es lo único que frena, y lo verifica re-evaluando."""
    if veredicto.estado != Estado.FRENADA or lectura.monto is None or veredicto.total is None:
        return None
    # Solo si las reglas son lo único que objeta: con cualquier otra alerta no se sugiere aflojarlas.
    motivos = veredicto.motivos
    if not motivos or any(m not in _AJUSTABLES for m in motivos):
        return None

    reglas = contexto.reglas
    nuevo_limite = (
        lectura.monto
        if (reglas.limite_por_pago is None or Motivo.SOBRE_LIMITE in motivos)
        else reglas.limite_por_pago
    )
    nuevo_presupuesto = (
        contexto.gastado_mes + veredicto.total
        if (reglas.presupuesto_mes is None or Motivo.SOBRE_PRESUPUESTO in motivos)
        else reglas.presupuesto_mes
    )
    simulado = evaluar(
        lectura,
        replace(contexto, reglas=Reglas(nuevo_limite, nuevo_presupuesto, reglas.dias_monto_repetido)),
    )
    if simulado.estado == Estado.FRENADA:
        return None

    cambios: dict[str, int] = {}
    if nuevo_limite != reglas.limite_por_pago:
        cambios["limite_por_pago"] = nuevo_limite
    if nuevo_presupuesto != reglas.presupuesto_mes:
        cambios["presupuesto_mes"] = nuevo_presupuesto
    if not cambios:
        return None

    partes = []
    if "limite_por_pago" in cambios:
        partes.append(f"subir tu límite por pago a {formato(nuevo_limite)}")
    if "presupuesto_mes" in cambios:
        partes.append(f"subir tu presupuesto del mes a {formato(nuevo_presupuesto)}")
    destino_estado = "lista" if simulado.estado == Estado.LISTA else "por verificar"
    texto = f"Para aprobarla necesitarías {' y '.join(partes)}; así quedaría {destino_estado} (verificado)."
    return {
        "texto": texto,
        "estado_resultante": simulado.estado.value,
        "limite_por_pago": a_texto(cambios.get("limite_por_pago")),
        "presupuesto_mes": a_texto(cambios.get("presupuesto_mes")),
        "verificado": True,
    }
