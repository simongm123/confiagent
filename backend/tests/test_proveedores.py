"""Libreta de proveedores: se agrega solo con el formulario y la confirmación de la persona."""

import pytest
from fastapi.testclient import TestClient

from confiagent import datos_demo
from confiagent.dominio.texto import validar_contra_texto
from confiagent.main import crear_app
from confiagent.servicios import proponer

NUEVO = {
    "nombre": "Taller Uno", "destino_tipo": "belotag", "destino_valor": "demo-taller-uno",
    "dominio_correo": "talleruno.example",
}


@pytest.fixture
def cliente(tmp_path):
    return TestClient(crear_app(f"sqlite:///{tmp_path / 'proveedores.db'}"))


def nombres(cliente):
    return [p["nombre"] for p in cliente.get("/api/proveedores").json()]


def proponer_nuevo(cliente, **cambios):
    return cliente.post("/api/proveedores/proponer", json={**NUEVO, **cambios})


def confirmar(cliente, propuesta_id):
    return cliente.post(f"/api/propuestas/{propuesta_id}/confirmar", json={})


def test_la_libreta_trae_los_proveedores_habituales_con_sus_pagos(cliente):
    laura = next(p for p in cliente.get("/api/proveedores").json() if p["nombre"] == "Laura Méndez")

    assert laura["destino"]["valor"] == "demo-laura-ficticia" and laura["pagos"] > 0


def test_no_entra_a_la_libreta_hasta_confirmar(cliente):
    tarjeta = proponer_nuevo(cliente).json()
    assert tarjeta["tipo"] == "proveedor" and "Taller Uno" not in nombres(cliente)

    assert confirmar(cliente, tarjeta["propuesta_id"]).status_code == 200
    assert "Taller Uno" in nombres(cliente)
    assert cliente.get("/api/eventos").json()["eventos"][0]["accion"] == "aprobado_proveedor"


@pytest.mark.parametrize(
    "cambios",
    [
        {"nombre": "LAURA MENDEZ"},
        {"dominio_correo": "lauramendes.example"},
        {"dominio_correo": "no es un dominio"},
        {"destino_valor": "dos palabras"},
        {"destino_tipo": "banco"},
    ],
    ids=["repetido", "dominio-parecido", "dominio-invalido", "cuenta-invalida", "red-desconocida"],
)
def test_rechaza_lo_que_no_debe_entrar(cliente, cambios):
    assert proponer_nuevo(cliente, **cambios).status_code == 422


def test_dos_propuestas_del_mismo_proveedor_solo_agregan_uno(cliente):
    primera, segunda = proponer_nuevo(cliente).json(), proponer_nuevo(cliente).json()

    assert confirmar(cliente, primera["propuesta_id"]).status_code == 200
    assert confirmar(cliente, segunda["propuesta_id"]).status_code == 409
    assert nombres(cliente).count("Taller Uno") == 1


def test_ya_en_la_libreta_su_factura_sale_lista_y_con_otra_cuenta_frenada(cliente):
    confirmar(cliente, proponer_nuevo(cliente).json()["propuesta_id"])

    def decidir(numero, cuenta):
        texto = f"FACTURA {numero}\nTaller Uno\nTotal: 100.00 USDT\nPagar a (belotag): {cuenta}"
        lectura = datos_demo.a_lectura(
            {"beneficiario": "Taller Uno", "numero": numero, "monto": "100.00", "moneda": "USDT",
             "destino": {"tipo": "belotag", "valor": cuenta}}
        )
        with cliente.app.state.fabrica() as sesion:
            from sqlalchemy import select

            from confiagent.db.modelos import Demo

            demo_id = sesion.scalar(select(Demo.id))
            return proponer.proponer_pago(sesion, demo_id, validar_contra_texto(lectura, texto))["estado"]

    assert decidir("TU-1", "demo-taller-uno") == "lista"
    assert decidir("TU-2", "demo-otra-cuenta") == "frenada"
