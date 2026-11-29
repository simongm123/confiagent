"""Correos de cobro: señales de suplantación calculadas en código."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from confiagent import datos_demo
from confiagent.db.modelos import Beneficiario, Factura
from confiagent.dominio.correo import imita_a, remitente, responder_a
from confiagent.main import crear_app


@pytest.fixture
def cliente(tmp_path):
    return TestClient(crear_app(f"sqlite:///{tmp_path / 'correo.db'}"))


def test_lee_remitente_y_responder_a():
    texto = "De: Ana <ana@x.example>\nReply-To: otro@y.example\n\nHola, de: nadie"

    assert (remitente(texto), responder_a(texto)) == ("ana@x.example", "otro@y.example")
    assert remitente("FACTURA 1\nTotal: 10 USDT") is None


@pytest.mark.parametrize(
    "falso",
    ["lauramendes.example", "1auramendez.example", "laurarnendez.example",
     "lauramendez-pagos.example", "l\u0430uramendez.example", "lauramendez.co"],
)
def test_reconoce_dominios_que_imitan_al_registrado(falso):
    assert imita_a(falso, ["lauramendez.example"]) == "lauramendez.example"


@pytest.mark.parametrize("otro", ["lauramendez.example", "correo.lauramendez.example", "pixelnorte.example"])
def test_no_acusa_al_dominio_propio_ni_a_uno_distinto(otro):
    assert imita_a(otro, ["lauramendez.example"]) is None


def test_los_dominios_de_la_demo_no_se_confunden_entre_si():
    for perfil in datos_demo.PERFILES:
        dominios = [b["dominio_correo"] for b in datos_demo.beneficiarios(perfil)]
        for dominio in dominios:
            assert imita_a(dominio, [otro for otro in dominios if otro != dominio]) is None


@pytest.mark.parametrize("correo", datos_demo.correos(), ids=lambda c: c["id"])
def test_cada_correo_de_ejemplo_llega_a_su_decision(cliente, correo):
    tarjeta = cliente.post(f"/api/ejemplos/{correo['id']}").json()

    assert tarjeta["estado"] == correo["esperado"]["estado"]
    assert sorted(m["codigo"] for m in tarjeta["motivos"]) == sorted(correo["esperado"]["motivos"])


def test_un_dominio_parecido_no_se_puede_aprobar(cliente):
    tarjeta = cliente.post("/api/ejemplos/E02").json()

    respuesta = cliente.post(
        f"/api/propuestas/{tarjeta['propuesta_id']}/confirmar", json={"verificado": True}
    )

    assert respuesta.status_code == 409
    assert cliente.get("/api/resumen").json()["saldo"] == "5200.00"


def test_el_proveedor_nuevo_entra_a_la_libreta_solo_al_aprobar(cliente):
    from confiagent.dominio.texto import validar_contra_texto
    from confiagent.servicios import proponer

    texto = (
        "De: Taller Uno <hola@talleruno.example>\nFACTURA TU-1\nTaller Uno\nTotal: 100.00 USDT\n"
        "Pagar a (belotag): demo-taller-ficticio"
    )
    lectura = datos_demo.a_lectura(
        {"beneficiario": "Taller Uno", "numero": "TU-1", "monto": "100.00", "moneda": "USDT",
         "destino": {"tipo": "belotag", "valor": "demo-taller-ficticio"}}
    )
    cliente.get("/api/resumen")
    fabrica = cliente.app.state.fabrica
    consulta = select(Beneficiario).where(Beneficiario.clave == "taller uno")
    with fabrica() as sesion:
        demo_id = sesion.scalar(select(Beneficiario.demo_id))
        tarjeta = proponer.proponer_pago(sesion, demo_id, validar_contra_texto(lectura, texto))
        assert sesion.scalar(consulta) is None  # proponer no registra a nadie

    cliente.post(f"/api/propuestas/{tarjeta['propuesta_id']}/confirmar", json={"verificado": True})

    with fabrica() as sesion:
        assert sesion.scalar(consulta).dominio_correo == "talleruno.example"
        assert sesion.scalar(select(Factura.texto)) == ""  # el correo no se guarda
