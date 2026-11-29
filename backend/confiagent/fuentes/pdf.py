"""Extrae el texto de un PDF adjunto. Un PDF es un archivo no confiable.

Se lee en un proceso aparte, con tiempo y memoria acotados y sin las variables de entorno del
servidor (no ve ninguna clave). Nada se guarda en disco. Este módulo no importa configuración.
"""

import io
import json
import os
import subprocess
import sys
import threading

MAX_PAGINAS = 3
MAX_CARACTERES = 4000
SEGUNDOS = 8
MEMORIA = 300 * 1024 * 1024

ILEGIBLE = "No pude leer ese PDF. Copia el texto de la factura y pégalo."
_MENSAJES = {
    "cifrado": "Ese PDF tiene contraseña. Copia el texto y pégalo.",
    "paginas": f"El PDF tiene más de {MAX_PAGINAS} páginas.",
    "sin_texto": "Ese PDF no tiene texto (parece una imagen o un escaneado). Todavía no puedo leerlo.",
    "largo": "El PDF tiene demasiado texto. Pega solo la factura.",
}
_UNO_A_LA_VEZ = threading.BoundedSemaphore(1)


class PdfNoValido(Exception):
    """El mensaje está escrito para la persona."""


def leer_pdf(datos: bytes) -> str:
    if not datos.startswith(b"%PDF-"):
        raise PdfNoValido("Ese archivo no es un PDF.")
    if not _UNO_A_LA_VEZ.acquire(timeout=SEGUNDOS):
        raise PdfNoValido("Estoy leyendo otro PDF. Intenta de nuevo en un momento.")
    try:
        proceso = subprocess.run(
            [sys.executable, "-m", "confiagent.fuentes.pdf"],
            input=datos,
            capture_output=True,
            check=False,
            timeout=SEGUNDOS,
            env={n: os.environ[n] for n in ("PATH", "PYTHONPATH", "SYSTEMROOT") if n in os.environ},
        )
        salida = json.loads(proceso.stdout)
    except (subprocess.TimeoutExpired, ValueError) as error:
        raise PdfNoValido(ILEGIBLE) from error
    finally:
        _UNO_A_LA_VEZ.release()
    if "error" in salida:
        raise PdfNoValido(_MENSAJES.get(salida["error"], ILEGIBLE))
    return salida["texto"]


def _extraer(datos: bytes) -> dict:
    from pypdf import PdfReader

    lector = PdfReader(io.BytesIO(datos))
    if lector.is_encrypted:
        return {"error": "cifrado"}
    if len(lector.pages) > MAX_PAGINAS:
        return {"error": "paginas"}
    texto = "\n".join(pagina.extract_text() or "" for pagina in lector.pages).strip()
    if not texto:
        return {"error": "sin_texto"}
    # No se recorta: un corte podría dejar fuera la cuenta o una alerta.
    if len(texto) > MAX_CARACTERES:
        return {"error": "largo"}
    return {"texto": texto}


def _principal() -> None:
    try:
        import resource

        resource.setrlimit(resource.RLIMIT_AS, (MEMORIA, MEMORIA))
    except (ImportError, ValueError, OSError):
        pass  # macOS y Windows no lo permiten; quedan el límite de tamaño y el de tiempo
    try:
        salida = _extraer(sys.stdin.buffer.read())
    except Exception:  # noqa: BLE001 (cualquier PDF roto se responde igual)
        salida = {"error": "ilegible"}
    sys.stdout.write(json.dumps(salida))


if __name__ == "__main__":
    _principal()
