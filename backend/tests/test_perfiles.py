"""Dos perfiles sobre el mismo motor (agencia y freelancer) con interruptor reversible."""

import pytest
from fastapi.testclient import TestClient

from confiagent import config, datos_demo
from confiagent.main import crear_app

FREELANCER = {"X-Perfil": "freelancer"}


@pytest.fixture
def cliente(tmp_path):
    return TestClient(crear_app(f"sqlite:///{tmp_path / 'pruebas.db'}"), raise_server_exceptions=False)


def resumen(cliente, cabeceras=None):
    return cliente.get("/api/resumen", headers=cabeceras).json()


def test_cada_perfil_tiene_sus_datos_y_no_se_mezclan(cliente):
    agencia = resumen(cliente)
    freelancer = resumen(cliente, FREELANCER)
    assert agencia["saldo"] == "5200.00"
    assert agencia["perfil"] == "agencia"
    assert agencia["freelancer_disponible"] is True
    assert freelancer["perfil"] == "freelancer"
    assert freelancer["agencia"] == datos_demo.escenario("freelancer")["agencia"]
    assert (freelancer["saldo"], freelancer["gastado_mes"]) == ("1848.00", "571.00")
    assert (freelancer["limite_por_pago"], freelancer["presupuesto_mes"]) == ("400.00", "1200.00")
    assert resumen(cliente) == agencia


def test_pagar_como_freelancer_no_toca_la_agencia(cliente):
    resumen(cliente)
    tarjeta = cliente.post("/api/ejemplos/C01", headers=FREELANCER).json()
    ruta = f"/api/propuestas/{tarjeta['propuesta_id']}/confirmar"
    assert cliente.post(ruta, json={"verificado": False}).status_code == 409
    assert cliente.post(ruta, json={"verificado": False}, headers=FREELANCER).status_code == 200
    assert resumen(cliente, FREELANCER)["saldo"] == "1668.00"
    assert resumen(cliente)["saldo"] == "5200.00"


@pytest.mark.parametrize("caso", datos_demo.casos("freelancer"), ids=lambda c: c["id"])
def test_ejemplos_del_freelancer(cliente, caso):
    resumen(cliente, FREELANCER)
    tarjeta = cliente.post(f"/api/ejemplos/{caso['id']}", headers=FREELANCER).json()
    assert tarjeta["estado"] == caso["esperado"]["estado"]
    assert [m["codigo"] for m in tarjeta["motivos"]] == caso["esperado"]["motivos"]


def test_reiniciar_conserva_el_perfil(cliente):
    inicial = resumen(cliente, FREELANCER)["saldo"]
    assert cliente.post("/api/reiniciar", headers=FREELANCER).json()["saldo"] == inicial


def test_perfil_desconocido_es_agencia(cliente):
    assert resumen(cliente, {"X-Perfil": "../otro"})["saldo"] == "5200.00"


def test_interruptor_freelancer_apagado_deja_solo_agencia(cliente, monkeypatch):
    monkeypatch.setattr(config, "FREELANCER_ACTIVO", False)
    datos = resumen(cliente, FREELANCER)
    assert datos["freelancer_disponible"] is False
    assert datos["perfil"] == "agencia"
    assert datos["saldo"] == "5200.00"


def test_bitacora_y_pendientes_aislados_por_perfil(cliente):
    resumen(cliente)
    resumen(cliente, FREELANCER)

    cliente.post("/api/ejemplos/C01", headers=FREELANCER)
    cliente.post("/api/ejemplos/C08", headers=FREELANCER)

    assert cliente.get("/api/pendientes").json() == []
    assert len(cliente.get("/api/pendientes", headers=FREELANCER).json()) == 2

    ev_agencia = cliente.get("/api/eventos").json()
    ev_freelancer = cliente.get("/api/eventos", headers=FREELANCER).json()
    assert ev_agencia["total"] == 0
    assert ev_agencia["integra"] is True
    assert ev_freelancer["total"] == 1
    assert ev_freelancer["integra"] is True
