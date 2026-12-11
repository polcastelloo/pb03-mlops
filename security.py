# =========================================================
# SEGURIDAD: API key + rate limit
# =========================================================
# Se usan como "dependencias" de FastAPI en las rutas protegidas.
#   - Sin API_KEY configurada en el servicio -> 503
#   - api_key ausente o incorrecta           -> 401
#   - Demasiadas peticiones por minuto        -> 429
# =========================================================

import time
from collections import defaultdict, deque

from fastapi import HTTPException, Query

from config import API_KEY, RATE_LIMIT_PER_MINUTE


def verificar_api_key(api_key: str = Query(default="")) -> str:
    """
    Dependencia de FastAPI. Protege una ruta exigiendo ?api_key=...
    (va en query para poder probarlo cómodo en Swagger).
    """
    if not API_KEY:
        # El servicio no tiene clave configurada: no se puede operar.
        raise HTTPException(status_code=503, detail="Servicio sin API_KEY configurada")
    if api_key != API_KEY:
        raise HTTPException(status_code=401, detail="API key ausente o incorrecta")
    return api_key


# --- Rate limit en memoria (ventana deslizante de 60 s) ---
_peticiones: dict[str, deque] = defaultdict(deque)


def comprobar_rate_limit(api_key: str = Query(default="")) -> None:
    """
    Dependencia de FastAPI. Limita las peticiones por minuto y clave.
    Supera el tope -> 429.
    """
    ahora = time.time()
    ventana = _peticiones[api_key]

    # Quitamos las peticiones de hace más de 60 s.
    while ventana and ahora - ventana[0] > 60:
        ventana.popleft()

    if len(ventana) >= RATE_LIMIT_PER_MINUTE:
        raise HTTPException(status_code=429, detail="Demasiadas peticiones, prueba en un minuto")

    ventana.append(ahora)
