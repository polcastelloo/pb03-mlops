# =========================================================
# BASE DE DATOS: engine, creación de tablas y acceso
# =========================================================
# Funciona igual con SQLite (local rápido) y PostgreSQL (Render),
# solo cambia DATABASE_URL.
# =========================================================

from sqlmodel import SQLModel, Session, create_engine, select

from config import DATABASE_URL
from src.models import Conversation, Message


# Para SQLite hace falta este flag; para Postgres no molesta.
_connect_args = (
    {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
)

engine = create_engine(DATABASE_URL, echo=False, connect_args=_connect_args)


def crear_tablas() -> None:
    """Crea las tablas si no existen (create_all al arrancar)."""
    SQLModel.metadata.create_all(engine)


def asegurar_conversacion(thread_id: str) -> None:
    """Crea la conversación de ese thread_id si aún no existe."""
    with Session(engine) as sesion:
        existe = sesion.get(Conversation, thread_id)
        if not existe:
            sesion.add(Conversation(thread_id=thread_id))
            sesion.commit()


def guardar_turno(thread_id: str, pregunta: str, respuesta: str) -> None:
    """Guarda el par user + assistant de un turno cerrado."""
    asegurar_conversacion(thread_id)
    with Session(engine) as sesion:
        sesion.add(Message(thread_id=thread_id, role="user", content=pregunta))
        sesion.add(Message(thread_id=thread_id, role="assistant", content=respuesta))
        sesion.commit()


def leer_mensajes(thread_id: str) -> list[Message]:
    """Devuelve los mensajes de un hilo, en orden temporal."""
    with Session(engine) as sesion:
        consulta = (
            select(Message)
            .where(Message.thread_id == thread_id)
            .order_by(Message.id)
        )
        return list(sesion.exec(consulta))
