"""Varias facturas en un mensaje y advertencias al agregar un proveedor."""

import pytest

from confiagent import datos_demo
from confiagent.dominio.texto import varias_facturas
from tests.test_agentes import ModeloFalso, armar, decir  # noqa: F401 (armar es un fixture)

DOS = (
    "FACTURA LM-108\nLaura Méndez\nTotal: 100.00 USDT\n\n"
    "FACTURA EN-2026-200\nEstudio Ñandú\nTotal: 200.00 USDT"
)


def test_ningun_documento_de_la_demo_se_toma_por_varias_facturas():
    documentos = [
        *datos_demo.casos(), *datos_demo.casos("freelancer"), *datos_demo.holdout(), *datos_demo.correos()
    ]

    assert [d["id"] for d in documentos if varias_facturas(d["texto"])] == []
    assert varias_facturas(DOS)


def test_con_dos_facturas_avisa_y_no_lee_ninguna(armar):  # noqa: F811
    cliente, modelo = armar(herramienta="preparar_pago")

    [tarjeta] = decir(cliente, DOS)["tarjetas"]

    assert tarjeta["tipo"] == "aviso" and "una por una" in tarjeta["texto"]
    assert modelo.llamadas == 1  # solo el orquestador: el lector no gasta en esto


@pytest.mark.parametrize(
    ("nombre", "cuenta", "fragmento"),
    [
        ("Laura Mendes", "demo-otra", "se parece mucho al de Laura Méndez"),
        ("Intruso SAS", "demo-laura-ficticia", "ya la usa Laura Méndez"),
        ("Taller Uno", "demo-taller-uno", ""),
    ],
)
def test_advierte_antes_de_confirmar_un_proveedor(armar, nombre, cuenta, fragmento):  # noqa: F811
    cliente, _ = armar()
    datos = {"nombre": nombre, "destino_tipo": "belotag", "destino_valor": cuenta, "dominio_correo": ""}

    alerta = cliente.post("/api/proveedores/proponer", json=datos).json()["alerta"]

    assert (fragmento in alerta) if fragmento else alerta == ""
