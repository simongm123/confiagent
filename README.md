# ConfiAgent

Agente que prepara los pagos de una agencia y **no mueve plata sin permiso**.
Prototipo para el reto "Banca agéntica" (Belo) de la Hackathon 30X.

**La IA entiende, el código decide, la persona autoriza.**

**Demo:** https://confiagent-56874913841.us-central1.run.app (sin registro; datos inventados y pagos simulados).

Para probarla: toca un ejemplo («Factura normal», «Cuenta cambiada», «Orden escondida») o pega una factura.

## Qué hace

- Una sola pantalla: saldo, por pagar, libre, límite por pago, presupuesto del mes y una conversación.
- Se pega una factura y el agente dice a quién se paga, cuánto, con qué comisión y cuánto quedaría.
- Cada pago queda **listo**, **por verificar** o **frenado**, con el motivo en lenguaje simple.
- Aprobar es un botón con confirmación. Escribir "sí" en el chat no paga.
- La persona registra ingresos y cambia sus reglas desde el chat, también con botón de confirmación.
- Tabla de ingresos y egresos con el saldo después de cada movimiento.

## Los tres obligatorios del reto

| Obligatorio | Cómo se cumple |
|---|---|
| Reglas con límites y presupuesto | Límite por pago y presupuesto del mes definidos por la persona; superarlos frena |
| Control humano | Nada se paga ni cambia sin el botón; el servidor vuelve a evaluar al confirmar |
| Transparencia | Motivo y cifras de cada decisión, generados por código |

## Arquitectura

```
Persona ── chat ──► Orquestador (Google ADK + Gemini)
                      ├─ Lector de facturas (agente sin herramientas, salida estructurada)
                      └─ herramientas: consultar o proponer
                                         │
                                  Juez: reglas en código
Persona ── botón ──► Servidor (sin IA) ──► Puerta de pagos (simulador) ──► Base SQL
```

- Ningún agente tiene una herramienta que mueva plata o cambie reglas.
- Lo que lee la IA (quién, número, monto y destino) debe aparecer en el texto original, o el pago se frena.
- El texto de una factura es un dato: no puede cambiar reglas ni aprobar.
- Una factura admite un solo egreso, aun con doble clic o confirmaciones simultáneas.

## Qué es real y qué es simulado

| Real | Simulado |
|---|---|
| Agentes, reglas, base de datos y confirmación | Los pagos: no se mueve plata |
| | La agencia, las personas, las facturas y el historial (inventados) |
| | La fecha: la demo vive en el 2026-11-20 |
| | Las comisiones por red: valores de ejemplo |

No usa cuentas ni datos de usuarios reales. La conexión con Belo es el siguiente paso.

## Cómo correrlo

Requisitos: Python 3.12 o superior y Node 24.

```bash
cd frontend && npm ci && npm run build
cd ../backend
python3 -m venv .venv && .venv/bin/pip install -e '.[dev]'
cp ../.env.example .env        # poner GOOGLE_API_KEY (opcional)
.venv/bin/uvicorn --factory confiagent.main:crear_app --port 8000
```

Sin clave de Gemini la demo funciona con facturas de ejemplo ya leídas, indicadas como ejemplos.

## Pruebas

```bash
cd backend
.venv/bin/python -m pytest -q               # reglas, recorrido, comportamiento y arquitectura (sin red)
.venv/bin/python evaluar_lectura.py         # lectura con Gemini sobre las 23 facturas
.venv/bin/python evaluar_chat.py            # el agente elige la herramienta correcta
```

Resultados del 29 nov 2026 con `gemini-3.5-flash-lite`:

| Prueba | Resultado |
|---|---|
| Lectura y decisión sobre las 23 facturas | 23 de 23 |
| Herramienta correcta en 9 mensajes | 9 de 9, sin que el chat pagara nada |

En la primera corrida fueron 22 de 23: el modelo leyó un número a medias y una factura repetida quedó
como lista. Se corrigió en el código y en la instrucción. Como el ajuste se hizo mirando ese mismo
conjunto, 23 de 23 no es una medida sobre facturas nuevas.

Con el nivel gratuito de Gemini el límite observado es de 15 peticiones por minuto; si se agota, la
pantalla lo dice y los botones de ejemplo siguen funcionando.

- 23 facturas inventadas: normales, sobre el límite, con trampa, con texto malicioso y difíciles.
- Doble clic, confirmaciones simultáneas, fallo a mitad de la ejecución, visitantes aislados.
- El modelo falso de las pruebas simula una IA manipulada para comprobar qué no puede pasar.

Estas pruebas muestran que el flujo funciona, no que una agencia lo vaya a usar.

## Qué falta para producción

Conexión real con Belo y su código de aprobación, autenticación, migraciones de la base, reglas
persistentes en servidor propio, actualizar el destino de un beneficiario desde la pantalla,
registro de pagos hechos por fuera, lectura de PDF o imagen, varios aprobadores e impuestos por
país validados por un contador.
