# =========================================================
# CONFIGURACIÓN DEL RAG (residuos_madrid)
# =========================================================
# Reutilizado del Project Break 1 (pb-rag-equipo_04).
# Las rutas apuntan ahora a la raíz del proyecto PB2.
# =========================================================

from pathlib import Path


# ---------------------------------------------------------
# RUTAS
# ---------------------------------------------------------
# rag_config.py vive en  <raiz>/rag/rag_config.py
# por lo que la raiz del proyecto es el padre de rag/.
BASE_DIR = Path(__file__).resolve().parent.parent

DATA_DIR = BASE_DIR / "data"
RAW_DIR = DATA_DIR / "raw"

CSV_DIR = RAW_DIR / "csv"
HTML_DIR = RAW_DIR / "html"

OUTPUT_DIR = BASE_DIR / "output"
CHUNKS_JSON = OUTPUT_DIR / "chunks.json"


# ---------------------------------------------------------
# CHUNKING
# ---------------------------------------------------------
CHUNK_SIZE = 1_000
CHUNK_OVERLAP = 100


# ---------------------------------------------------------
# EMBEDDINGS
# ---------------------------------------------------------
EMBEDDINGS_JSON = OUTPUT_DIR / "embeddings.json"

EMBEDDING_MODEL = "gemini-embedding-2"
EMBEDDING_DIMENSIONS = 768

EMBED_BATCH_SIZE = 50
MAX_CHUNKS_EMBED = None
EMBED_BATCH_PAUSE_SECONDS = 32
EMBED_MAX_RETRIES = 5
EMBED_RETRY_SECONDS = 60


# ---------------------------------------------------------
# CHROMADB
# ---------------------------------------------------------
CHROMA_DIR = OUTPUT_DIR / "chroma_db"
CHROMA_COLLECTION_NAME = "residuos_madrid"
CHROMA_DISTANCE = "cosine"
INDEX_BATCH_SIZE = 100


# ---------------------------------------------------------
# RETRIEVAL
# ---------------------------------------------------------
TOP_K = 5

# Umbral de abstención sobre la distancia coseno del mejor
# chunk recuperado. Si incluso el chunk más cercano queda
# por encima de este valor, consideramos que la pregunta
# está fuera del corpus y el RAG se abstiene.
#   distancia 0   -> idéntico
#   distancia ~1  -> sin relación
DISTANCIA_MAX_RELEVANTE = 0.75

QUERIES_DIR = BASE_DIR / "queries"
EVAL_QUERIES_JSON = QUERIES_DIR / "eval_queries.json"


# ---------------------------------------------------------
# GENERACIÓN
# ---------------------------------------------------------
# Modelo usado para redactar la respuesta final anclada al
# contexto recuperado. (mismo proveedor que el resto del
# proyecto: Gemini)
GENERATION_MODEL = "gemini-flash-lite-latest"
GENERATION_TEMPERATURE = 0.2
