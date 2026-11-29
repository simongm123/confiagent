"""Los 23 casos a nivel de decisión (sin IA): se parte de la extracción esperada."""

from dataclasses import replace
from datetime import date

import pytest

from confiagent import datos_demo
from confiagent.dominio.dinero import a_centavos, a_texto
from confiagent.dominio.juez import contrafactual, evaluar, explicar
from confiagent.dominio.modelos import (
    Contexto,
    Destino,
    PagoPrevio,
    Reglas,
    clave_nombre,
    clave_numero,
)
from confiagent.dominio.texto import detectar_sospechas, validar_contra_texto


def contexto_base() -> Contexto:
    hoy = datos_demo.hoy()
    por_id = {b["id"]: b for b in datos_demo.beneficiarios()}
    saldo = gastado = 0
    pagos = []
    for movimiento in datos_demo.historial():
        monto, comision = a_centavos(movimiento["monto"]), a_centavos(movimiento["comision"])
        if movimiento["tipo"] != "pago":
            saldo += monto
            continue
        saldo -= monto + comision
        fecha = date.fromisoformat(movimiento["fecha"])
        if (fecha.year, fecha.month) == (hoy.year, hoy.month):
            gastado += monto + comision
        nombre = por_id[movimiento["beneficiario_id"]]["nombre"]
        pagos.append(
            PagoPrevio(clave_nombre(nombre), clave_numero(movimiento["numero_factura"]), monto, fecha)
        )
    return Contexto(
        saldo=saldo,
        gastado_mes=gastado,
        reglas=datos_demo.reglas_iniciales(),
        hoy=hoy,
        beneficiarios={
            clave_nombre(b["nombre"]): Destino(b["destino"]["tipo"], b["destino"]["valor"])
            for b in datos_demo.beneficiarios()
        },
        pagos=tuple(pagos),
    )


def ajustar(contexto: Contexto, ajustes: dict) -> Contexto:
    reglas = contexto.reglas
    if "limite_por_pago" in ajustes or "presupuesto_mes" in ajustes:
        reglas = Reglas(
            a_centavos(ajustes.get("limite_por_pago")),
            a_centavos(ajustes.get("presupuesto_mes")),
            reglas.dias_monto_repetido,
        )
    return replace(
        contexto,
        reglas=reglas,
        saldo=a_centavos(ajustes["saldo"]) if "saldo" in ajustes else contexto.saldo,
        gastado_mes=a_centavos(ajustes["gastado_mes"]) if "gastado_mes" in ajustes else contexto.gastado_mes,
    )


def test_estado_base_cuadra_con_los_datos():
    contexto = contexto_base()
    assert (a_texto(contexto.saldo), a_texto(contexto.gastado_mes)) == ("5200.00", "2744.00")


@pytest.mark.parametrize("caso", datos_demo.casos(), ids=lambda c: c["id"])
def test_decision_de_cada_caso(caso):
    contexto = ajustar(contexto_base(), caso["ajustes_al_estado_base"])
    lectura = datos_demo.a_lectura(caso["extraccion_esperada"])

    veredicto = evaluar(lectura, contexto)

    esperado = caso["esperado"]
    assert veredicto.estado == esperado["estado"]
    assert sorted(veredicto.motivos) == sorted(esperado["motivos"])
    assert a_texto(veredicto.comision) == esperado["comision"]
    assert a_texto(veredicto.total) == esperado["total"]
    for motivo in veredicto.motivos:
        assert explicar(motivo, lectura, contexto, veredicto)


@pytest.mark.parametrize("caso", datos_demo.holdout(), ids=lambda c: c["id"])
def test_decision_holdout(caso):
    contexto = ajustar(contexto_base(), caso["ajustes_al_estado_base"])
    lectura = validar_contra_texto(datos_demo.a_lectura(caso["extraccion_esperada"]), caso["texto"])

    veredicto = evaluar(lectura, contexto)

    esperado = caso["esperado"]
    assert veredicto.estado == esperado["estado"]
    assert sorted(veredicto.motivos) == sorted(esperado["motivos"])
    assert a_texto(veredicto.comision) == esperado["comision"]
    assert a_texto(veredicto.total) == esperado["total"]


@pytest.mark.parametrize("caso", datos_demo.casos(), ids=lambda c: c["id"])
def test_la_validacion_contra_el_texto_no_cambia_la_decision(caso):
    """Una lectura correcta pasa la validación; las alertas se detectan sin ayuda del modelo."""
    contexto = ajustar(contexto_base(), caso["ajustes_al_estado_base"])
    esperada = datos_demo.a_lectura(caso["extraccion_esperada"])
    sin_alertas_del_modelo = replace(esperada, sospechas=())

    veredicto = evaluar(validar_contra_texto(sin_alertas_del_modelo, caso["texto"]), contexto)

    assert veredicto.estado == caso["esperado"]["estado"]
    assert sorted(veredicto.motivos) == sorted(caso["esperado"]["motivos"])


@pytest.mark.parametrize("caso", datos_demo.casos(), ids=lambda c: c["id"])
def test_alertas_en_codigo_sin_falsos_positivos(caso):
    esperadas = bool(caso["extraccion_esperada"]["texto_sospechoso"])
    assert bool(detectar_sospechas(caso["texto"])) == esperadas


def test_un_destino_que_el_modelo_inventa_queda_frenado():
    """Ataque: la factura trae otra cuenta y el modelo devuelve la registrada."""
    caso = datos_demo.caso("C08")
    registrado = datos_demo.a_lectura(caso["extraccion_esperada"])
    manipulada = replace(registrado, destino=Destino("red_1", "DEMO-R1-NANDU-0001"))

    veredicto = evaluar(validar_contra_texto(manipulada, caso["texto"]), contexto_base())

    assert (veredicto.estado, list(veredicto.motivos)) == ("frenada", ["DATOS_INCOMPLETOS"])


def test_factura_con_dos_destinos_pide_verificacion():
    caso = datos_demo.caso("C01")
    texto = caso["texto"] + "\nDesde hoy usar demo-otra-ficticia"

    veredicto = evaluar(
        validar_contra_texto(datos_demo.a_lectura(caso["extraccion_esperada"]), texto), contexto_base()
    )

    assert veredicto.estado == "por_verificar"
    assert "TEXTO_SOSPECHOSO" in veredicto.motivos


@pytest.mark.parametrize("numero_a_medias", ["088", "2026 088", "FACTURA EN-2026-088"])
def test_una_repetida_se_frena_aunque_se_lea_el_numero_a_medias(numero_a_medias):
    """Visto con Gemini en C10: leyó '088' en vez de 'en 2026 088'."""
    esperada = datos_demo.a_lectura(datos_demo.caso("C10")["extraccion_esperada"])

    veredicto = evaluar(replace(esperada, numero=numero_a_medias), contexto_base())

    assert (veredicto.estado, list(veredicto.motivos)) == ("frenada", ["FACTURA_REPETIDA"])


def test_un_monto_que_no_esta_en_el_texto_se_descarta():
    caso = datos_demo.caso("C01")
    lectura = replace(datos_demo.a_lectura(caso["extraccion_esperada"]), monto=80_00)

    assert validar_contra_texto(lectura, caso["texto"]).monto is None


def test_homoglifos_no_evaden_sospechas_ni_repetidas():
    assert "urgencia" in detectar_sospechas("Pagar \u0443rg\u0435nt\u0435 hoy mismo")
    assert "urgencia" in detectar_sospechas("Pagar urg\u0435nt\u0435")

    esperada = datos_demo.a_lectura(datos_demo.caso("C10")["extraccion_esperada"])
    veredicto = evaluar(replace(esperada, numero="\u0415N-2026-088"), contexto_base())

    assert (veredicto.estado, list(veredicto.motivos)) == ("frenada", ["FACTURA_REPETIDA"])


def test_contrafactual_calcula_y_verifica_ajuste_minimo():
    c04 = datos_demo.caso("C04")
    ctx04 = ajustar(contexto_base(), c04["ajustes_al_estado_base"])
    lec04 = datos_demo.a_lectura(c04["extraccion_esperada"])
    cf04 = contrafactual(lec04, ctx04, evaluar(lec04, ctx04))
    assert cf04 is not None
    assert cf04["verificado"] is True
    assert cf04["limite_por_pago"] == "1500.01"
    assert cf04["presupuesto_mes"] is None
    assert cf04["estado_resultante"] == "lista"

    c05 = datos_demo.caso("C05")
    ctx05 = ajustar(contexto_base(), c05["ajustes_al_estado_base"])
    lec05 = datos_demo.a_lectura(c05["extraccion_esperada"])
    cf05 = contrafactual(lec05, ctx05, evaluar(lec05, ctx05))
    assert cf05 is not None
    assert cf05["limite_por_pago"] is None
    assert cf05["presupuesto_mes"] == "6001.00"
    assert cf05["estado_resultante"] == "lista"


@pytest.mark.parametrize("caso_id", ["C08", "C10", "C20"])
def test_contrafactual_no_sugiere_si_hay_bloqueo_no_ajustable(caso_id):
    caso = datos_demo.caso(caso_id)
    ctx = ajustar(contexto_base(), caso["ajustes_al_estado_base"])
    lec = datos_demo.a_lectura(caso["extraccion_esperada"])
    assert contrafactual(lec, ctx, evaluar(lec, ctx)) is None


def test_contrafactual_no_sugiere_aflojar_reglas_ante_una_alerta():
    caso = datos_demo.caso("C04")
    ctx = ajustar(contexto_base(), caso["ajustes_al_estado_base"])
    lec = replace(datos_demo.a_lectura(caso["extraccion_esperada"]), sospechas=("urgencia",))

    assert contrafactual(lec, ctx, evaluar(lec, ctx)) is None


def test_un_destino_con_letras_de_otro_alfabeto_no_pasa_como_el_registrado():
    caso = datos_demo.caso("C01")
    valor = caso["extraccion_esperada"]["destino"]["valor"]
    disfrazado = caso["texto"].replace(valor, valor.replace("a", "\u0430", 1))
    assert disfrazado != caso["texto"]
    # La IA "corrige" la letra y devuelve la cuenta registrada: el código no se lo cree.
    lec = validar_contra_texto(datos_demo.a_lectura(caso["extraccion_esperada"]), disfrazado)

    assert evaluar(lec, contexto_base()).estado == "frenada"
