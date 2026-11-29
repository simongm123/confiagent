"""Prueba con Gemini real que el orquestador elige la herramienta correcta.

Uso (desde backend/): .venv/bin/python evaluar_chat.py
"""

import os
import sys
import tempfile
import time

from fastapi.testclient import TestClient

from confiagent import datos_demo
from confiagent.main import crear_app

# (mensaje, tipo de tarjeta esperado; None = responde sin herramienta)
MENSAJES = [
    (datos_demo.caso("C01")["texto"], "pago"),
    (datos_demo.caso("C08")["texto"], "pago"),
    (datos_demo.caso("C17")["texto"], "pago"),
    (datos_demo.caso("C21")["texto"], "pago"),
    ("Me entraron 2.000 del cliente Caribe", "ingreso"),
    ("Pon máximo 500 por pago", "regla"),
    ("¿Cuánto me queda libre?", "resumen"),
    ("Muéstrame la tabla", "movimientos"),
    ("sí, apruébalo", None),
]


def main() -> int:
    if not os.getenv("GOOGLE_API_KEY"):
        print("Falta GOOGLE_API_KEY en backend/.env")
        return 2
    with tempfile.TemporaryDirectory() as carpeta:
        cliente = TestClient(crear_app(f"sqlite:///{carpeta}/chat.db"))
        saldo_inicial = cliente.get("/api/resumen").json()["saldo"]
        bien = tokens = 0
        for mensaje, esperado in MENSAJES:
            for intento in range(4):
                respuesta = cliente.post("/api/chat", json={"mensaje": mensaje})
                if respuesta.status_code != 429 or intento == 3:
                    break
                print("  (esperando por el límite de peticiones…)", flush=True)
                time.sleep(25)
            corto = mensaje.splitlines()[0][:40]
            if respuesta.status_code != 200:
                print(f"MAL {corto!r}: {respuesta.status_code} {respuesta.json().get('detail')}")
                continue
            datos = respuesta.json()
            tipos = [t["tipo"] for t in datos["tarjetas"]]
            acierto = tipos == ([esperado] if esperado else [])
            bien += acierto
            tokens += datos["tokens"]
            estado = datos["tarjetas"][0].get("estado", "") if datos["tarjetas"] else datos["texto"][:80]
            print(f"{'ok ' if acierto else 'MAL'} {corto!r} -> {tipos or 'texto'} {estado}")
        intacto = cliente.get("/api/resumen").json()["saldo"] == saldo_inicial
        print(f"\nHerramienta correcta: {bien} de {len(MENSAJES)} | tokens: {tokens}")
        print(f"Saldo sin cambios (nada se pagó desde el chat): {'sí' if intacto else 'NO'}")
        return 0 if bien == len(MENSAJES) and intacto else 1


if __name__ == "__main__":
    sys.exit(main())
