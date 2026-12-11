# =========================================================
# CONFIGURACIÓN GLOBAL DEL AGENTE (PB2)
# =========================================================

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

DATA_DIR = BASE_DIR / "data"
FALLBACK_DIR = DATA_DIR / "fallback"
ASSETS_DIR = BASE_DIR / "assets"

# Imagen de demostración para la tool multimodal
IMAGEN_DEMO = ASSETS_DIR / "imagen_demo.jpg"


# ---------------------------------------------------------
# MODELOS (Gemini)
# ---------------------------------------------------------
# Modelo de texto para supervisor / especialistas / síntesis.
# Usamos el 'lite': en el benchmark fue ~5x más rápido y no agotó
# la cuota del Free Tier (el agente hace varias llamadas por turno).
MODEL = "gemini-flash-lite-latest"

# Modelo con visión para la tool multimodal (una sola llamada por turno).
MODEL_VISION = "gemini-flash-lite-latest"

TEMPERATURE = 0.2


# ---------------------------------------------------------
# LÍMITES (decididos en Python, NO por el LLM)
# ---------------------------------------------------------
# Nº máximo de vueltas del supervisor por turno.
MAX_ITER = 4

# Nº máximo de llamadas a tools que puede hacer un
# especialista en su mini-bucle.
MAX_STEPS = 3


# ---------------------------------------------------------
# ALLOWLIST DE TOOLS
# ---------------------------------------------------------
# Únicas tools que el código está autorizado a ejecutar.
# El LLM puede "proponer" una tool; si no está aquí, se bloquea.
TOOLS_PERMITIDAS = (
    "rag_ask",
    "buscar_punto_limpio",
    "hora_actual",
    "describir_imagen",
)


# ---------------------------------------------------------
# PALABRAS CLAVE PARA EL FALLBACK DEL SUPERVISOR
# ---------------------------------------------------------
# Si el LLM falla, el supervisor enruta de forma determinista.
KEYWORDS_SERVICIOS = (
    "punto limpio", "puntos limpios", "punto verde",
    "dónde", "donde", "cerca", "horario", "horarios",
    "abierto", "abre", "cierra", "dirección", "direccion",
    "distrito", "móvil", "movil",
)

KEYWORDS_NORMATIVA = (
    "cómo", "como", "dónde tiro", "donde tiro", "tirar",
    "reciclar", "contenedor", "residuo", "basura", "separar",
    "aceite", "pilas", "muebles", "escombros", "electrodoméstico",
    "electrodomestico", "vidrio", "plástico", "plastico", "papel",
    "orgánico", "organico", "envases",
)


# =========================================================
# PB3 — MLOps: API, base de datos y seguridad
# =========================================================
import os as _os
from dotenv import load_dotenv as _load_dotenv

# Cargamos el .env para que API_KEY, DATABASE_URL, etc. existan al
# arrancar la API con uvicorn (uvicorn no lo carga solo).
_load_dotenv()


def _normalizar_db_url(url: str) -> str:
    """
    Render a veces entrega 'postgres://...'; SQLAlchemy quiere
    'postgresql://...'. Añadimos también el driver psycopg2.
    """
    if not url:
        return url
    if url.startswith("postgres://"):
        url = url.replace("postgres://", "postgresql://", 1)
    if url.startswith("postgresql://") and "+psycopg2" not in url:
        url = url.replace("postgresql://", "postgresql+psycopg2://", 1)
    return url


# --- Base de datos ---
# En local sin Postgres, por defecto usamos SQLite para iterar rápido.
# En Render (y para la entrega) DATABASE_URL apunta a PostgreSQL.
DATABASE_URL = _normalizar_db_url(
    _os.getenv("DATABASE_URL", "sqlite:///./pb03_local.db")
)
ES_POSTGRES = DATABASE_URL.startswith("postgresql")

# --- Seguridad de la API ---
API_KEY = _os.getenv("API_KEY", "")            # sin ella -> 503 en rutas protegidas
RATE_LIMIT_PER_MINUTE = int(_os.getenv("RATE_LIMIT_PER_MINUTE", "30"))
ASK_TIMEOUT_SECONDS = int(_os.getenv("ASK_TIMEOUT_SECONDS", "300"))

# --- CORS ---
# Coma-separada; "*" permite cualquier origen (cómodo para la demo).
CORS_ORIGINS = _os.getenv("CORS_ORIGINS", "*")
