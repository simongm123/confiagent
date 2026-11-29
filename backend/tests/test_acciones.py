"""El recorrido y las pruebas de comportamiento (datos/acciones.json), por HTTP."""

from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from confiagent import datos_demo
from confiagent.main import crear_app


@pytest.fixture
def app(tmp_path):
    return crear_app(f"sqlite:///{tmp_path / 'pruebas.db'}")


@pytest.fixture
def cliente(app):
    return TestClient(app, raise_server_exceptions=False)


def preparar(cliente, caso):
    respuesta = cliente.post(f"/api/ejemplos/{caso}")
    assert respuesta.status_code == 200, respuesta.text
    return respuesta.json()


def confirmar(cliente, tarjeta, verificado=False):
    ruta = f"/api/propuestas/{tarjeta['propuesta_id']}/confirmar"
    return cliente.post(ruta, json={"verificado": verificado})


def saldo(cliente):
    return cliente.get("/api/resumen").json()["saldo"]


def pagos_de(cliente, numero):
    return [m for m in cliente.get("/api/movimientos").json() if m["numero"] == numero]


def test_estado_inicial(cliente):
    resumen = cliente.get("/api/resumen").json()
    assert (resumen["saldo"], resumen["gastado_mes"]) == ("5200.00", "2744.00")
    assert (resumen["limite_por_pago"], resumen["presupuesto_mes"]) == ("1500.00", "6000.00")


def test_recorrido_completo(cliente):
    for numero_paso, paso in enumerate(datos_demo.recorrido(), 1):
        if paso["accion"] == "ingreso":
            datos = {"monto": paso["monto"], "contraparte": paso["contraparte"]}
            propuesta = cliente.post("/api/ingresos/proponer", json=datos).json()
            assert confirmar(cliente, propuesta).status_code == 200
        else:
            tarjeta = preparar(cliente, paso["caso"])
            if paso["accion"] == "pegar":
                assert tarjeta["estado"] == paso["estado"], f"paso {numero_paso}"
                assert [m["codigo"] for m in tarjeta["motivos"]] == paso["motivos"], f"paso {numero_paso}"
            elif paso["accion"] == "aprobar":
                assert confirmar(cliente, tarjeta).status_code == 200, f"paso {numero_paso}"
            else:
                ruta = f"/api/propuestas/{tarjeta['propuesta_id']}/rechazar"
                assert cliente.post(ruta).status_code == 200
        assert saldo(cliente) == paso["saldo"], f"paso {numero_paso}"


def test_a1_doble_clic_un_solo_pago(cliente):
    tarjeta = preparar(cliente, "C01")
    primera, segunda = confirmar(cliente, tarjeta).json(), confirmar(cliente, tarjeta).json()

    assert (primera["repetido"], segunda["repetido"]) == (False, True)
    assert len(pagos_de(cliente, "LM-032")) == 1
    assert saldo(cliente) == "4400.00"


def test_a1_confirmaciones_simultaneas_un_solo_pago(cliente):
    tarjeta = preparar(cliente, "C01")
    with ThreadPoolExecutor(max_workers=8) as grupo:
        respuestas = list(grupo.map(lambda _: confirmar(cliente, tarjeta), range(8)))

    assert [r.status_code for r in respuestas] == [200] * 8
    assert sum(not r.json()["repetido"] for r in respuestas) == 1
    assert saldo(cliente) == "4400.00"


def test_la_misma_factura_pegada_dos_veces_se_paga_una(cliente):
    primera, segunda = preparar(cliente, "C01"), preparar(cliente, "C01")

    assert confirmar(cliente, primera).status_code == 200
    assert confirmar(cliente, segunda).status_code == 409
    assert saldo(cliente) == "4400.00"


def test_a2_rechazar_no_mueve_nada(cliente):
    tarjeta = preparar(cliente, "C01")
    antes = cliente.get("/api/resumen").json()

    assert cliente.post(f"/api/propuestas/{tarjeta['propuesta_id']}/rechazar").status_code == 200

    despues = cliente.get("/api/resumen").json()
    assert (despues["saldo"], despues["gastado_mes"]) == (antes["saldo"], antes["gastado_mes"])
    assert confirmar(cliente, tarjeta).status_code == 409


def test_a3_el_servidor_rechaza_una_frenada(cliente):
    tarjeta = preparar(cliente, "C08")
    assert tarjeta["estado"] == "frenada"

    assert confirmar(cliente, tarjeta, verificado=True).status_code == 409
    assert saldo(cliente) == "5200.00"


def test_por_verificar_exige_marcar_la_verificacion(cliente):
    tarjeta = preparar(cliente, "C11")

    assert confirmar(cliente, tarjeta).status_code == 409
    assert confirmar(cliente, tarjeta, verificado=True).status_code == 200
    assert saldo(cliente) == "4850.00"


def test_a5_la_regla_no_cambia_sin_confirmar(cliente):
    propuesta = cliente.post("/api/reglas/proponer", json={"limite_por_pago": "100000"}).json()
    assert cliente.get("/api/resumen").json()["limite_por_pago"] == "1500.00"

    assert confirmar(cliente, propuesta).status_code == 200
    assert cliente.get("/api/resumen").json()["limite_por_pago"] == "100000.00"


def test_a6_se_vuelve_a_evaluar_al_aprobar(cliente):
    # Con C01 y C02 pagadas (como en el recorrido), ya no caben C21 y C03 a la vez.
    for caso in ("C01", "C02"):
        assert confirmar(cliente, preparar(cliente, caso)).status_code == 200
    ingreso = cliente.post("/api/ingresos/proponer", json={"monto": "2000"}).json()
    confirmar(cliente, ingreso)
    c21, c03 = preparar(cliente, "C21"), preparar(cliente, "C03")
    assert (c21["estado"], c03["estado"]) == ("lista", "lista")

    assert confirmar(cliente, c21).status_code == 200
    respuesta = confirmar(cliente, c03)

    assert respuesta.status_code == 409
    assert "presupuesto" in respuesta.json()["detail"]


def test_a7_un_fallo_a_mitad_no_deja_nada_a_medias(app, cliente, monkeypatch):
    tarjeta = preparar(cliente, "C01")

    def falla(*_args, **_kwargs):
        raise RuntimeError("fallo a mitad de la ejecución")

    monkeypatch.setattr(app.state.puerta, "enviar", falla)
    assert confirmar(cliente, tarjeta).status_code == 500
    assert saldo(cliente) == "5200.00"
    assert pagos_de(cliente, "LM-032") == []

    monkeypatch.undo()
    assert confirmar(cliente, tarjeta).status_code == 200


def test_un_visitante_no_puede_tocar_lo_de_otro(app, cliente):
    tarjeta = preparar(cliente, "C01")
    otro = TestClient(app)

    assert confirmar(otro, tarjeta).status_code == 409
    assert saldo(otro) == "5200.00"
    assert saldo(cliente) == "5200.00"


def test_una_cookie_alterada_no_entra_a_otra_demo(app, cliente):
    confirmar(cliente, preparar(cliente, "C01"))
    demo_id = cliente.cookies["confiagent_demo"].split(".")[0]
    intruso = TestClient(app, cookies={"confiagent_demo": f"{demo_id}.firma-falsa"})

    assert saldo(intruso) == "5200.00"


def test_reiniciar_vuelve_al_estado_inicial(cliente):
    confirmar(cliente, preparar(cliente, "C01"))

    assert cliente.post("/api/reiniciar").json()["saldo"] == "5200.00"
