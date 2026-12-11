# =========================================================
# CONTRATO DE LA API (Pydantic)
# =========================================================
# Definen la "forma" de lo que entra y sale por HTTP.
# FastAPI los usa para validar (422 si el body es inválido)
# y para generar el Swagger solo.
# =========================================================

from pydantic import BaseModel


class AskIn(BaseModel):
    """Body de POST /ask."""
    pregunta: str
    thread_id: str = "default"
    auto_aprobar: bool = True   # cómodo para probar en Swagger


class AskOut(BaseModel):
    """Respuesta de /ask y /approve."""
    respuesta: str
    thread_id: str
    done: bool
    pendiente_hitl: bool
    error: str | None = None


class ApproveIn(BaseModel):
    """Body de POST /approve."""
    thread_id: str
    aprobado: bool   # True aprueba, False rechaza


class MessageOut(BaseModel):
    """Un mensaje del historial (GET /threads/{id}/messages)."""
    role: str
    content: str
