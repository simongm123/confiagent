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
