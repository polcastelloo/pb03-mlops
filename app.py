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
from fastapi.responses import HTMLResponse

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
# PÁGINA DE CHAT (raíz) — interfaz sencilla para usar el agente
# sin Swagger. La API key se escribe en la propia página (no va
# en el código).
# ---------------------------------------------------------
PAGINA_CHAT = """<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Asistente de residuos de Madrid</title>
<style>
 :root{--verde:#2e7d32;--bg:#f4f6f4;}
 *{box-sizing:border-box;font-family:system-ui,Segoe UI,Roboto,sans-serif;}
 body{margin:0;background:var(--bg);color:#1b1b1b;}
 header{background:var(--verde);color:#fff;padding:16px 20px;}
 header h1{margin:0;font-size:1.15rem;}
 header p{margin:4px 0 0;font-size:.85rem;opacity:.9;}
 .wrap{max-width:760px;margin:0 auto;padding:16px;}
 .key{display:flex;gap:8px;margin-bottom:12px;}
 .key input{flex:1;padding:10px;border:1px solid #ccc;border-radius:8px;}
 #chat{background:#fff;border:1px solid #e3e3e3;border-radius:12px;padding:16px;min-height:300px;max-height:60vh;overflow:auto;}
 .msg{margin:10px 0;padding:10px 14px;border-radius:12px;max-width:85%;white-space:pre-wrap;line-height:1.45;}
 .user{background:#e3f2e4;margin-left:auto;}
 .bot{background:#f0f0f0;}
 .bar{display:flex;gap:8px;margin-top:12px;}
 .bar input{flex:1;padding:12px;border:1px solid #ccc;border-radius:10px;font-size:1rem;}
 .bar button{padding:12px 18px;background:var(--verde);color:#fff;border:0;border-radius:10px;font-size:1rem;cursor:pointer;}
 .muted{color:#888;font-size:.85rem;}
 a{color:var(--verde);}
</style>
</head>
<body>
<header>
 <h1>&#9851; Asistente de residuos de Madrid</h1>
 <p>Agente (LangGraph) + RAG, publicado con FastAPI &middot; PostgreSQL &middot; Docker &middot; Render &middot; <a href="/docs">API /docs</a></p>
</header>
<div class="wrap">
 <div class="key"><input id="apikey" type="password" placeholder="Pega aqui la API key de demo"></div>
 <div id="chat"><div class="msg bot">Hola. Preguntame sobre residuos, reciclaje o puntos limpios en Madrid. (Introduce la API key arriba.)</div></div>
 <div class="bar">
   <input id="pregunta" placeholder="&iquest;Donde tiro el aceite usado?" onkeydown="if(event.key==='Enter')enviar()">
   <button onclick="enviar()">Enviar</button>
 </div>
 <p class="muted">Free tier: la primera respuesta puede tardar ~50s si el servicio estaba dormido.</p>
</div>
<script>
 const tid = 'web-' + Math.random().toString(36).slice(2,10);
 const chat = document.getElementById('chat');
 function add(t,c){const d=document.createElement('div');d.className='msg '+c;d.textContent=t;chat.appendChild(d);chat.scrollTop=chat.scrollHeight;return d;}
 async function enviar(){
   const key=document.getElementById('apikey').value.trim();
   const inp=document.getElementById('pregunta'); const q=inp.value.trim();
   if(!q) return;
   if(!key){add('Primero pega la API key de demo arriba.','bot');return;}
   add(q,'user'); inp.value='';
   const p=add('Pensando...','bot');
   try{
     const r=await fetch('/ask?api_key='+encodeURIComponent(key),{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({pregunta:q,thread_id:tid,auto_aprobar:true})});
     const j=await r.json();
     if(r.status===401){p.textContent='API key incorrecta.';return;}
     p.textContent=j.respuesta||JSON.stringify(j);
   }catch(e){p.textContent='Error: '+e;}
 }
</script>
</body>
</html>"""


# ---------------------------------------------------------
# RUTAS PÚBLICAS
# ---------------------------------------------------------
@app.get("/", response_class=HTMLResponse)
def home():
    """Página de chat sencilla para usar el agente sin Swagger."""
    return PAGINA_CHAT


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
