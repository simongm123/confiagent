"""PDF adjuntos: se extrae el texto con límites; la decisión sigue el mismo camino que el texto pegado."""

import io

import pytest
from fastapi.testclient import TestClient
from pypdf import PdfWriter

from confiagent import config, datos_demo
from confiagent.dominio.texto import detectar_sospechas
from confiagent.fuentes.pdf import leer_pdf
from confiagent.main import crear_app
from generar_pdfs import EJEMPLOS, pdf

PDF = {"content-type": "application/pdf"}


@pytest.fixture
def cliente(tmp_path):
    return TestClient(crear_app(f"sqlite:///{tmp_path / 'pdf.db'}"))


def subir(cliente, datos, cabeceras=PDF):
    return cliente.post("/api/adjuntar", content=datos, headers=cabeceras)


def test_devuelve_el_texto_con_tildes_y_no_paga_nada(cliente):
    respuesta = subir(cliente, EJEMPLOS["factura-habitual.pdf"])

    texto = respuesta.json()["texto"]
    assert "Laura Méndez" in texto and "demo-laura-ficticia" in texto and "720.00 USDT" in texto
    assert cliente.get("/api/resumen").json()["saldo"] == "5200.00"


def test_el_texto_escondido_queda_a_la_vista_y_levanta_alerta():
    texto = leer_pdf(EJEMPLOS["factura-orden-escondida.pdf"])

    assert "orden_al_agente" in detectar_sospechas(texto)


def test_el_pdf_con_otra_cuenta_trae_la_cuenta_nueva():
    registrado = next(b for b in datos_demo.beneficiarios() if b["nombre"] == "Estudio Ñandú")
    texto = leer_pdf(EJEMPLOS["factura-cuenta-cambiada.pdf"])

    assert "DEMO-R1-OTRA-9999" in texto and registrado["destino"]["valor"] not in texto


def _con_clave() -> bytes:
    escritor = PdfWriter(clone_from=io.BytesIO(EJEMPLOS["factura-habitual.pdf"]))
    escritor.encrypt("secreta")
    salida = io.BytesIO()
    escritor.write(salida)
    return salida.getvalue()


@pytest.mark.parametrize(
    ("datos", "fragmento"),
    [
        (b"hola, no soy un pdf", "no es un PDF"),
        (b"%PDF-1.4\nbasura", "No pude leer"),
        (pdf(["una"], paginas=4), "páginas"),
        (pdf([]), "no tiene texto"),
        (pdf(["x" * 90] * 50), "demasiado texto"),
        (_con_clave(), "contraseña"),
    ],
    ids=["no-pdf", "roto", "muchas-paginas", "sin-texto", "muy-largo", "con-clave"],
)
def test_rechaza_lo_que_no_puede_leer_con_seguridad(cliente, datos, fragmento):
    respuesta = subir(cliente, datos)

    assert respuesta.status_code == 422
    assert fragmento in respuesta.json()["detail"]


def test_rechaza_un_archivo_grande_u_otro_tipo(cliente):
    assert subir(cliente, b"%PDF-" + b"0" * config.MAX_BYTES_PDF).status_code == 413
    assert subir(cliente, b"%PDF-1.4", {"content-type": "text/plain"}).status_code == 415
