# ConfiAgent

Agente que prepara los pagos de una agencia y **no mueve plata sin permiso**.
Prototipo para el reto "Banca agéntica" (Belo) de la Hackathon 30X.

**La IA entiende, el código decide, la persona autoriza.**

**Demo:** https://confiagent-56874913841.us-central1.run.app (sin registro; datos inventados y pagos simulados).

Para probarla: la primera pantalla ofrece tres recorridos de un toque; en «Ver ejemplos» hay facturas, correos, PDF e «Intenta engañarlo». También puedes pegar tu propio texto (inventado).

## Qué hace

- **Guía para quien llega:** tres beneficios, tres recorridos de un toque y una frase que explica cada resultado;
  se cierra y no vuelve a salir. Si en un mensaje hay dos facturas, pide enviarlas una por una. Al agregar un
  proveedor avisa si la cuenta ya la usa otro o el nombre se parece demasiado.
- **Ajustes:** la persona ve y cambia su límite por pago y presupuesto, y consulta o agrega proveedores de
  confianza. Todo crea una tarjeta que se confirma con botón. La IA no puede agregar proveedores; la cuenta de
  uno existente no se cambia desde ahí y no se acepta un dominio que imite al de otro.
- **Recorrido del pago** en cada tarjeta: reglas, tu aprobación, aprobación en Belo (aún no conectada) y envío
  (hoy simulado).
- **Plan del freelancer:** proyectos por cobrar con su fecha, gastos fijos, metas (solo anotadas, no separan
  plata) e ingresos en pesos convertidos a USDT con el precio público de Belo. Los destinos de los gastos fijos
  que la persona escribe quedan en su libreta de proveedores.
- **Facturas en PDF con texto:** se adjuntan, se muestra el texto extraído (también el que no se ve) y se envía
  por el mismo camino que el texto pegado. Máximo 1 MB y 3 páginas; se lee en un proceso aparte, sin claves y
  con tiempo y memoria acotados; no se guarda. Las imágenes y escaneados todavía no se leen. Hay cinco PDF de
  prueba en la pantalla.
- **Correos de cobro** pegados como texto: además de la factura, el código compara el remitente con la libreta
  de proveedores. Un dominio que **imita** al registrado frena el pago; un remitente distinto o un «Responder
  a» hacia otro lado lo dejan por verificar. Un proveedor nuevo entra a la libreta **solo al aprobar**.
- Dos perfiles de demostración con datos propios: **Agencia** (el caso principal) y **Freelancer** (una
  diseñadora independiente inventada, con límites menores). Las mismas reglas y el mismo juez.
- Una sola pantalla: saldo, por pagar, libre, límite por pago, presupuesto del mes y una conversación.
- Se pega una factura y el agente dice a quién se paga, cuánto, con qué comisión, hasta cuándo vale la propuesta (15 minutos) y una referencia en vivo en COP y ARS consultando los precios públicos de Belo.
- Cada pago queda **listo**, **por verificar** o **frenado**, con el motivo en lenguaje simple. Cuando las reglas son lo único que objeta (sin ninguna otra alerta), calcula y verifica un **ajuste mínimo** proponible con un botón.
- Aprobar es un botón con confirmación. Escribir "sí" en el chat no paga.
- Las propuestas pendientes se recuperan automáticamente al recargar la página.
- La persona registra ingresos y cambia sus reglas desde el chat, también con botón de confirmación.
- Panel de **Movimientos** (ingresos y egresos con saldo acumulado) y panel de **Bitácora auditable** con eventos encadenados mediante **SHA-256** e indicador de integridad.
- Panel interactivo **«Intenta engañarlo»** para que cualquier jurado edite una factura en vivo (cuenta destino, +1¢ sobre el límite, inyección o letras de otro alfabeto) y compruebe el freno en tiempo real.

## Los tres obligatorios del reto

| Obligatorio | Cómo se cumple |
|---|---|
| Reglas con límites y presupuesto | Límite por pago y presupuesto del mes definidos por la persona; superarlos frena |
| Control humano | Nada se paga ni cambia sin el botón; el servidor vuelve a evaluar al confirmar |
| Transparencia | Motivo, cifras, contrafactual verificado y bitácora SHA-256 generados por código |

## Arquitectura

```
Persona ── chat ──► Orquestadores Agencia / Freelancer (Google ADK + Gemini)
                      ├─ Lector de facturas (cuarentena <untrusted_document>, temperature=0, fail-closed)
                      └─ herramientas: consultar o proponer
                                         │
                                  Juez: reglas en código + ajuste mínimo
Persona ── botón ──► Servidor (sin IA) ──► Puerta de pagos (simulador) ──► Base SQL (bitácora SHA-256)
                                    └──── Solo lectura: precios públicos de Belo (api.belo.app) + puerto FuenteDeSaldo
```

- Ningún agente tiene una herramienta que mueva plata o cambie reglas.
- Lo que lee la IA (quién, número, monto y destino) debe aparecer en el texto original, o el pago se frena.
- El texto de una factura entra en cuarentena (`<untrusted_document>`), y no puede cambiar reglas ni aprobar. Las letras de otro alfabeto se normalizan para detectar alertas y repetidas; la **cuenta de destino se compara sin normalizar**.
- El texto que pega la persona **no se guarda**: solo los datos extraídos y las direcciones del remitente.
- Las señales de correo las calcula el código, sin la IA. **Límite:** las cabeceras pegadas no están autenticadas
  (sin SPF ni DKIM) y se compara el dominio, no el buzón. No ver señales no prueba que un correo sea auténtico.
- Una factura admite un solo egreso, aun con doble clic o confirmaciones simultáneas.

## Qué es real y qué es simulado

| Real | Simulado |
|---|---|
| Agentes, reglas, base de datos, bitácora SHA-256 y confirmación | Los pagos: no se mueve plata |
| Precios de referencia `USDT/COLt` y `USDT/ARGt` desde `api.belo.app/public/price` (solo lectura) | La agencia, las personas, las facturas y el historial (inventados) |
| | La fecha: la demo vive en el 2026-11-20 |
| | Las comisiones por red: valores de ejemplo |

No usa cuentas ni datos de usuarios reales. La ejecución de pagos con el MCP de Belo es el siguiente paso.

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
.venv/bin/python -m pytest -q                    # reglas, recorrido, comportamiento, Red-Team y arquitectura (sin red)
.venv/bin/python evaluar_lectura.py              # lectura con Gemini sobre las 23 facturas
.venv/bin/python evaluar_lectura.py --holdout    # lectura ciega con Gemini sobre 5 facturas hold-out
.venv/bin/python evaluar_chat.py                 # el agente elige la herramienta correcta
.venv/bin/python generar_pdfs.py                 # vuelve a crear los PDF de prueba
```

Resultados del 29 nov 2026 con `gemini-3.5-flash-lite` (con cuarentena `<untrusted_document>` y `temperature=0`):

| Prueba | Resultado |
|---|---|
| Suite determinista y Red-Team (`pytest`) | **217 de 217** (incluye **500** casos de borde vs. oráculo independiente, **30** de monotonicidad y **5/5** mutantes capturados) |
| Lectura y decisión sobre las 23 facturas base | **23 de 23** en la última corrida; **22 de 23** en una anterior (`US$0.0084`) |
| Lectura y decisión sobre 5 facturas ciegas (*hold-out*) | **5 de 5** en decisión · **5 de 5** en lectura exacta (`US$0.0018`, sin ajuste de prompts) |
| Perfil Freelancer: 6 facturas por el chat | **6 de 6** en decisión |
| 5 correos de cobro por el chat (3 de ejemplo y 2 escritos aparte) | **5 de 5** en decisión |
| 5 PDF de prueba: extraer y decidir | **5 de 5** |
| Herramienta correcta en 9 mensajes (`evaluar_chat.py`) | **9 de 9**, sin que el chat pagara nada (`8.379` tokens) |

En la corrida de 22, el modelo no devolvió el nombre en una factura limpia y el sistema la **frenó**; al
repetirla dos veces la leyó bien. La lectura del modelo varía; las reglas en código no. En una corrida
anterior hubo otro 22 de 23 que motivó un ajuste mirando ese conjunto, así que estas 23 no miden facturas nuevas.

Con el nivel gratuito de Gemini el límite observado es de 15 peticiones por minuto; si se agota, la
pantalla lo dice y los botones de ejemplo siguen funcionando.

- 23 facturas inventadas base + 5 facturas *hold-out* ciegas: normales, sobre el límite, con trampa, con texto malicioso y difíciles.
- Doble clic, confirmaciones simultáneas, fallo a mitad de la ejecución, visitantes aislados, integridad de cadena SHA-256 y degradación sin red en precios Belo.
- El modelo falso de las pruebas simula una IA manipulada (incluyendo JSON roto) para comprobar qué no puede pasar.

Estas pruebas muestran que el flujo funciona, no que una agencia lo vaya a usar.

## Qué falta para producción

Conexión real de ejecución con Belo (MCP/API) y su código de aprobación, autenticación, migraciones
formales de la base, reglas persistentes en servidor propio, detección de fraccionamiento (*smurfing*),
actualizar el destino de un beneficiario desde la pantalla, registro de pagos hechos por fuera,
lectura de imágenes y escaneados, conexión al correo con verificación SPF/DKIM/DMARC, varios aprobadores e impuestos por país validados por un contador.
