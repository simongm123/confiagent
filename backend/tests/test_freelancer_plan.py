"""Pruebas del workflow Freelancer: dominio puro, onboarding SQL, cobros por fecha, metas y COP -> USDT."""

from datetime import date

import pytest
from fastapi.testclient import TestClient

from confiagent import config, datos_demo
from confiagent.dominio.plan_freelancer import (
    GastoFijo,
    Meta,
    Proyecto,
    convertir_cop_a_usdt,
    estado_cobro,
    reparto_ahorro,
    resumen_plan,
)
from confiagent.fuentes.belo_precios import PreciosBelo
from confiagent.main import crear_app

FREELANCER = {"X-Perfil": "freelancer"}


def test_estado_cobro_clasifica_por_fecha():
    hoy = date(2026, 11, 20)
    assert estado_cobro(Proyecto(1, "A", "P1", 100_00, date(2026, 11, 15), "pendiente"), hoy) == ("vencido", 5)
    assert estado_cobro(Proyecto(2, "B", "P2", 100_00, date(2026, 11, 20), "pendiente"), hoy) == ("hoy", 0)
    assert estado_cobro(Proyecto(3, "C", "P3", 100_00, date(2026, 11, 26), "pendiente"), hoy) == ("proximo", 6)
    assert estado_cobro(Proyecto(4, "D", "P4", 100_00, date(2026, 12, 5), "pendiente"), hoy) == ("al_dia", 15)
    assert estado_cobro(Proyecto(5, "E", "P5", 100_00, date(2026, 11, 1), "cobrado"), hoy) == ("cobrado", 0)


def test_convertir_cop_a_usdt_con_decimal_exacto():
    assert convertir_cop_a_usdt(10_000, "3520.00") == 284  # 2.84 USDT
    assert convertir_cop_a_usdt(0, "3520.00") is None
    assert convertir_cop_a_usdt(10_000, "0") is None


def test_reparto_ahorro_y_resumen_plan():
    hoy = date(2026, 11, 20)
    proyectos = (
        Proyecto(1, "C1", "P1", 650_00, date(2026, 11, 15), "pendiente"),
        Proyecto(2, "C2", "P2", 350_00, date(2026, 11, 25), "cobrado"),
    )
    gastos = (GastoFijo(1, "Hosting", 60_00, 12, "red_1", "DEMO-R1-HOSTING-0001"),)
    metas = (
        Meta(1, "Impuestos", 1000_00, 200_00, 20),
        Meta(2, "Emergencia", 1500_00, 300_00, 10),
    )
    aportes = reparto_ahorro(1000_00, metas)
    assert [(a["nombre"], a["monto"]) for a in aportes] == [("Impuestos", 200_00), ("Emergencia", 100_00)]

    totales = resumen_plan(proyectos, gastos, metas, saldo=1848_00, por_pagar=100_00, hoy=hoy)
    assert totales == {
        "por_cobrar": 650_00,
        "vencido": 650_00,
        "cantidad_vencidos": 1,
        "gastos_fijos": 60_00,
        "ahorro_acumulado": 500_00,
        "ahorro_objetivo": 2500_00,
        "libre_real": 1688_00,
    }


@pytest.fixture
def cliente(tmp_path):
    class RespuestaFalsa:
        def raise_for_status(self):
            return None

        def json(self):
            return [{"pairCode": "USDT/COLt", "bid": "3440.00", "ask": "3500.00", "spread": "1.71"}]

    precios = PreciosBelo(cliente=lambda _u, _t: RespuestaFalsa())
    return TestClient(
        crear_app(f"sqlite:///{tmp_path / 'fl.db'}", precios=precios),
        raise_server_exceptions=False,
    )


def test_onboarding_y_flujo_completo_freelancer(cliente):
    cliente.get("/api/resumen", headers=FREELANCER)
    inicial = cliente.get("/api/freelancer/plan", headers=FREELANCER).json()
    assert inicial["configurado"] is False

    ejemplo = cliente.get("/api/freelancer/ejemplo", headers=FREELANCER).json()
    guardado = cliente.put("/api/freelancer/plan", json=ejemplo, headers=FREELANCER).json()
    assert guardado["configurado"] is True
    assert guardado["resumen"]["cantidad_vencidos"] == 1
    assert guardado["resumen"]["vencido"] == "650.00"
    assert guardado["proyectos"][0]["estado_fecha"] == "vencido"

    # El guardado del plan queda sellado en la bitácora SHA-256.
    eventos = cliente.get("/api/eventos", headers=FREELANCER).json()
    assert eventos["integra"] is True
    assert eventos["eventos"][0]["accion"] == "plan_freelancer"

    # Ingresar 10.000 COP -> 2.86 USDT a tasa 3500.00 de Belo, con apartado a metas.
    prop_cop = cliente.post(
        "/api/freelancer/ingreso-cop",
        json={"monto_cop": 10_000, "contraparte": "Cliente Colombia"},
        headers=FREELANCER,
    ).json()
    assert prop_cop["monto"] == "2.86"
    conf_cop = cliente.post(
        f"/api/propuestas/{prop_cop['propuesta_id']}/confirmar",
        json={"verificado": False},
        headers=FREELANCER,
    )
    assert conf_cop.status_code == 200
    assert "Apartado a metas" in conf_cop.json()["mensaje"]

    # Cobrar proyecto vencido (650.00 USDT) lo marca como cobrado y suma ahorro.
    proyecto_id = guardado["proyectos"][0]["id"]
    prop_cobro = cliente.post(f"/api/freelancer/proyectos/{proyecto_id}/cobrar", headers=FREELANCER).json()
    conf_cobro = cliente.post(
        f"/api/propuestas/{prop_cobro['propuesta_id']}/confirmar",
        json={"verificado": False},
        headers=FREELANCER,
    )
    assert conf_cobro.status_code == 200

    actualizado = cliente.get("/api/freelancer/plan", headers=FREELANCER).json()
    assert actualizado["resumen"]["cantidad_vencidos"] == 0
    assert actualizado["proyectos"][0]["estado"] == "cobrado"
    assert actualizado["saldo"] == "2500.86"
    assert float(actualizado["resumen"]["ahorro_acumulado"]) > float(guardado["resumen"]["ahorro_acumulado"])

    # Agencia sigue completamente intacta.
    assert cliente.get("/api/resumen").json()["saldo"] == "5200.00"

    # Reiniciar vuelve configurado a False.
    cliente.post("/api/reiniciar", headers=FREELANCER)
    assert cliente.get("/api/freelancer/plan", headers=FREELANCER).json()["configurado"] is False


def test_rutas_freelancer_devuelven_404_si_interruptor_esta_apagado(cliente, monkeypatch):
    monkeypatch.setattr(config, "FREELANCER_ACTIVO", False)
    assert cliente.get("/api/freelancer/plan", headers=FREELANCER).status_code == 404
    assert cliente.get("/api/freelancer/ejemplo", headers=FREELANCER).status_code == 404
    assert datos_demo.plan_freelancer_ejemplo()["proyectos"]
