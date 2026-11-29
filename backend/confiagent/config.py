"""Configuración por variables de entorno. Ningún secreto vive en el código."""

import os
import secrets
from pathlib import Path

from dotenv import load_dotenv

RAIZ_BACKEND = Path(__file__).resolve().parent.parent
load_dotenv(RAIZ_BACKEND / ".env")

DATABASE_URL = os.getenv("DATABASE_URL") or f"sqlite:///{RAIZ_BACKEND / 'confiagent.db'}"
# Firma la cookie del visitante. Sin valor fijo, las sesiones se pierden al reiniciar.
SECRETO_COOKIE = os.getenv("SECRETO_COOKIE") or secrets.token_hex(32)
COOKIE_SEGURA = os.getenv("COOKIE_SEGURA", "false").lower() == "true"
FRONTEND_DIST = Path(os.getenv("FRONTEND_DIST", RAIZ_BACKEND.parent / "frontend" / "dist"))

MINUTOS_VIGENCIA_PROPUESTA = 15
MAX_CARACTERES_MENSAJE = 4000

# Modelo y precios (USD por millón de tokens) para el costo estimado.
MODELO = os.getenv("MODELO") or "gemini-3.5-flash-lite"
PRECIO_ENTRADA = float(os.getenv("PRECIO_ENTRADA") or 0.30)
PRECIO_SALIDA = float(os.getenv("PRECIO_SALIDA") or 2.50)

# Topes para que una demo pública no vacíe la clave.
MAX_TOKENS_SALIDA = int(os.getenv("MAX_TOKENS_SALIDA") or 2048)
TOPE_TOKENS_DEMO = int(os.getenv("TOPE_TOKENS_DEMO") or 60_000)
TOPE_TOKENS_DIA = int(os.getenv("TOPE_TOKENS_DIA") or 1_500_000)
# Interruptor: apaga la IA y deja solo los ejemplos ya leídos.
IA_ACTIVA = (os.getenv("IA_ACTIVA") or "true").lower() == "true"

# Interruptor: habilita o deshabilita el perfil Freelancer en una sola variable.
FREELANCER_ACTIVO = (os.getenv("FREELANCER_ACTIVO") or "true").lower() == "true"

MAX_BYTES_PDF = 1_000_000

# API pública de precios de Belo (sin clave, solo lectura).
BELO_PRECIOS_ACTIVO = (os.getenv("BELO_PRECIOS_ACTIVO") or "true").lower() == "true"
BELO_PRECIOS_URL = os.getenv("BELO_PRECIOS_URL") or "https://api.belo.app/public/price"

# Nunca guardar el texto de las facturas en las trazas.
os.environ.setdefault("ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS", "false")
