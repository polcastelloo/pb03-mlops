# =========================================================
# MODELOS DE DATOS (SQLModel)
# =========================================================
# Dos tablas unidas por thread_id:
#   Conversation : una por hilo de conversación
#   Message      : cada mensaje (user / assistant) de ese hilo
# =========================================================

from datetime import datetime, timezone
from typing import Optional

from sqlmodel import SQLModel, Field


def _ahora() -> datetime:
    """Fecha/hora actual con zona horaria (UTC)."""
    return datetime.now(timezone.utc)


class Conversation(SQLModel, table=True):
    """Un hilo de conversación, identificado por thread_id."""
    thread_id: str = Field(primary_key=True)
    created_at: datetime = Field(default_factory=_ahora)


class Message(SQLModel, table=True):
    """Un mensaje dentro de un hilo (role = 'user' | 'assistant')."""
    id: Optional[int] = Field(default=None, primary_key=True)
    thread_id: str = Field(index=True, foreign_key="conversation.thread_id")
    role: str
    content: str
    created_at: datetime = Field(default_factory=_ahora)
