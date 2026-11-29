"""El recorrido y las pruebas de comportamiento (datos/acciones.json), por HTTP."""

from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from confiagent import datos_demo
from confiagent.db.modelos import Evento
from confiagent.fuentes.belo_precios import PreciosBelo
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


def test_pendientes_se_recuperan_y_desaparecen_al_resolver(cliente):
    tarjeta = preparar(cliente, "C01")
    pendientes = cliente.get("/api/pendientes").json()
    assert len(pendientes) == 1
    assert pendientes[0]["propuesta_id"] == tarjeta["propuesta_id"]
    assert pendientes[0]["vence"].endswith("Z")

    assert confirmar(cliente, tarjeta).status_code == 200
    assert cliente.get("/api/pendientes").json() == []


def test_bitacora_registra_decisiones_y_detecta_alteracion(app, cliente):
    confirmar(cliente, preparar(cliente, "C01"))
    preparar(cliente, "C08")
    t11 = preparar(cliente, "C11")
    cliente.post(f"/api/propuestas/{t11['propuesta_id']}/rechazar")

    bitacora = cliente.get("/api/eventos").json()
    assert bitacora["integra"] is True
    assert bitacora["total"] == 4
    acciones = [e["accion"] for e in bitacora["eventos"]]
    assert acciones == ["rechazado_pago", "por_verificar", "frenada", "aprobado_pago"]
    assert "Nube Creativa" in bitacora["eventos"][0]["detalle"]
    assert "NC-001" in bitacora["eventos"][0]["detalle"]

    # Alterar una fila en BD debe invalidar la cadena SHA-256.
    with app.state.fabrica() as sesion:
        evento = sesion.query(Evento).first()
        evento.detalle = "Detalle alterado"
        sesion.commit()

    assert cliente.get("/api/eventos").json()["integra"] is False


def test_precios_belo_parsea_y_degrada_sin_red(tmp_path):
    class RespuestaFalsa:
        def __init__(self, datos):
            self._datos = datos

        def raise_for_status(self):
            return None

        def json(self):
            return self._datos

    carga = [
        {"pairCode": "USDT/COLt", "bid": "3441.24", "ask": "3519.535", "spread": "2.224"},
        {"pairCode": "USDT/ARGt", "bid": "1732.999", "ask": "1750.999", "spread": "1.027"},
    ]
    precios_ok = PreciosBelo(cliente=lambda _u, _t: RespuestaFalsa(carga))
    cliente_ok = TestClient(crear_app(f"sqlite:///{tmp_path / 'p1.db'}", precios=precios_ok))
    res_ok = cliente_ok.get("/api/precios").json()
    assert res_ok["disponible"] is True
    assert res_ok["pares"]["COP"]["bid"] == "3441.24"
    assert res_ok["pares"]["ARS"]["bid"] == "1733.00"

    def falla(_u, _t):
        raise RuntimeError("sin red")

    precios_err = PreciosBelo(cliente=falla)
    cliente_err = TestClient(crear_app(f"sqlite:///{tmp_path / 'p2.db'}", precios=precios_err))
    res_err = cliente_err.get("/api/precios").json()
    assert res_err["disponible"] is False
    assert res_err["pares"] == {}
