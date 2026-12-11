# =========================================================
# API REST (FastAPI) — el agente del PB2, publicado
# =========================================================
#   GET  /health                         -> pulso (sin clave)
#   GET  /docs                           -> Swagger (sin clave)
#   POST /ask                            -> un turno del agente (clave)
#   POST /approve                        -> HITL aprobar/rechazar (clave)
#   GET  /threads/{thread_id}/messages   -> historial de Postgres (clave)
# =========================================================

import time
import asyncio
import logging

from fastapi import FastAPI, Depends, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware

from config import ES_POSTGRES, ASK_TIMEOUT_SECONDS, CORS_ORIGINS
from schemas import AskIn, AskOut, ApproveIn, MessageOut
from security import verificar_api_key, comprobar_rate_limit
from src import db
from src.agent import procesar_turno, aprobar_plan, rechazar_plan


# --- Logging (sin secretos) ---
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
log = logging.getLogger("api")


app = FastAPI(
    title="Asistente de residuos de Madrid — API",
    description="El agente multiagente del PB2, publicado como servicio.",
    version="1.0.0",
)

# CORS: orígenes desde config (coma-separados; '*' = cualquiera)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in CORS_ORIGINS.split(",")],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Guardamos la pregunta pendiente de cada hilo (para HITL manual).
# Es en memoria: un reinicio pierde un HITL a medias (ver informe).
_pendientes: dict[str, str] = {}

# Creamos las tablas al cargar el módulo (idempotente). Así existen
# tanto con uvicorn como con el TestClient.
db.crear_tablas()


@app.on_event("startup")
def al_arrancar():
    """Crea las tablas al arrancar el servicio (por si acaso)."""
    db.crear_tablas()


@app.middleware("http")
async def log_peticiones(request: Request, call_next):
    """Un log por petición: método, ruta, thread_id, duración y status."""
    inicio = time.time()
    respuesta = await call_next(request)
    duration_ms = int((time.time() - inicio) * 1000)
    thread_id = getattr(request.state, "thread_id", "-")
    log.info(
        f"{request.method} {request.url.path} thread_id={thread_id} "
        f"duration_ms={duration_ms} status={respuesta.status_code}"
    )
    return respuesta


# ---------------------------------------------------------
# RUTAS PÚBLICAS
# ---------------------------------------------------------
@app.get("/health")
def health():
    """Pulso del servicio. Indica que el almacenamiento es Postgres."""
    return {
        "status": "ok",
        "storage": "postgres" if ES_POSTGRES else "sqlite",
    }


# ---------------------------------------------------------
# RUTAS PROTEGIDAS (api_key)
# ---------------------------------------------------------
@app.post("/ask", response_model=AskOut)
async def ask(
    body: AskIn,
    request: Request,
    api_key: str = Depends(verificar_api_key),
    _rl: None = Depends(comprobar_rate_limit),
):
    request.state.thread_id = body.thread_id

    # Ejecutamos el turno con límite de tiempo (-> 504 si se pasa).
    try:
        resultado = await asyncio.wait_for(
            asyncio.to_thread(procesar_turno, body.pregunta, body.thread_id),
            timeout=ASK_TIMEOUT_SECONDS,
        )
    except asyncio.TimeoutError:
        raise HTTPException(status_code=504, detail="El turno superó el tiempo máximo")

    # Con auto_aprobar, si queda en HITL lo cerramos solos (cómodo en Swagger).
    if body.auto_aprobar and resultado["pendiente_hitl"]:
        ap = await asyncio.to_thread(aprobar_plan, body.thread_id)
        resultado["respuesta"] = ap.get("respuesta") or resultado["respuesta"]
        resultado["done"] = ap["done"]
        resultado["pendiente_hitl"] = False
    elif resultado["pendiente_hitl"]:
        # HITL manual: recordamos la pregunta para guardarla al aprobar.
        _pendientes[body.thread_id] = body.pregunta

    # Turno cerrado -> guardamos en la base de datos.
    if resultado["done"]:
        db.guardar_turno(body.thread_id, body.pregunta, resultado["respuesta"])

    return AskOut(
        respuesta=resultado["respuesta"],
        thread_id=body.thread_id,
        done=resultado["done"],
        pendiente_hitl=resultado["pendiente_hitl"],
        error=None,
    )


@app.post("/approve", response_model=AskOut)
def approve(
    body: ApproveIn,
    request: Request,
    api_key: str = Depends(verificar_api_key),
    _rl: None = Depends(comprobar_rate_limit),
):
    request.state.thread_id = body.thread_id

    if body.aprobado:
        res = aprobar_plan(body.thread_id)
        respuesta = res.get("respuesta", "")
        done = res["done"]
        # Guardamos el turno cerrado (recuperamos la pregunta pendiente).
        if done:
            pregunta = _pendientes.pop(body.thread_id, "")
            db.guardar_turno(body.thread_id, pregunta, respuesta)
    else:
        rechazar_plan(body.thread_id)
        _pendientes.pop(body.thread_id, None)
        respuesta = ""
        done = False

    return AskOut(
        respuesta=respuesta,
        thread_id=body.thread_id,
        done=done,
        pendiente_hitl=False,
        error=None,
    )


@app.get("/threads/{thread_id}/messages", response_model=list[MessageOut])
def mensajes(
    thread_id: str,
    api_key: str = Depends(verificar_api_key),
    _rl: None = Depends(comprobar_rate_limit),
):
    filas = db.leer_mensajes(thread_id)
    return [MessageOut(role=m.role, content=m.content) for m in filas]
