# =========================================================
# FRONT (Streamlit) — CLIENTE HTTP de la API
# =========================================================
# No importa el grafo ni ejecuta tools: solo habla HTTP con la
# API (en local o en la URL de Render).
#
#   streamlit run front/streamlit_app.py
#
# Config por entorno (o .env en la carpeta front/):
#   API_BASE_URL  (p. ej. http://127.0.0.1:8000  o  la URL de Render)
#   API_KEY
# =========================================================

import os
import uuid

import requests
import streamlit as st
from dotenv import load_dotenv

load_dotenv()

API_BASE_URL = os.getenv("API_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
API_KEY = os.getenv("API_KEY", "")

st.set_page_config(page_title="Residuos Madrid — API", page_icon="♻️")


# ---------------------------------------------------------
# ESTADO
# ---------------------------------------------------------
def _nueva_conversacion():
    st.session_state.thread_id = f"ui-{uuid.uuid4().hex[:8]}"
    st.session_state.pendiente = None   # respuesta a la espera de HITL


if "thread_id" not in st.session_state:
    _nueva_conversacion()


# ---------------------------------------------------------
# LLAMADAS A LA API
# ---------------------------------------------------------
def api_get(path: str):
    return requests.get(f"{API_BASE_URL}{path}", params={"api_key": API_KEY}, timeout=320)


def api_post(path: str, body: dict):
    return requests.post(
        f"{API_BASE_URL}{path}", params={"api_key": API_KEY}, json=body, timeout=320
    )


# ---------------------------------------------------------
# BARRA LATERAL: salud + control
# ---------------------------------------------------------
with st.sidebar:
    st.header("Servicio")
    st.caption(f"API: {API_BASE_URL}")
    try:
        h = api_get("/health").json()
        st.success(f"Vivo · almacenamiento: {h.get('storage')}")
    except Exception as e:
        st.error(f"API no disponible: {e}")

    st.divider()
    st.button("🔄 Nueva conversación", on_click=_nueva_conversacion)
    st.caption(f"thread_id: `{st.session_state.thread_id}`")


# ---------------------------------------------------------
# CHAT
# ---------------------------------------------------------
st.title("♻️ Asistente de residuos de Madrid")
st.caption("Front (Streamlit) → API (FastAPI + agente) → PostgreSQL")

# Historial leído de la API (de Postgres, no de memoria del front)
try:
    historial = api_get(f"/threads/{st.session_state.thread_id}/messages").json()
    for m in historial:
        with st.chat_message(m["role"]):
            st.markdown(m["content"])
except Exception:
    st.info("Aún no hay historial para este hilo.")

# Plan pendiente de aprobación (HITL manual)
if st.session_state.pendiente:
    with st.chat_message("assistant"):
        st.markdown(st.session_state.pendiente)
    st.warning("Revisa el plan y decide:")
    col_a, col_b = st.columns(2)
    with col_a:
        if st.button("✅ Aprobar", use_container_width=True):
            api_post("/approve", {"thread_id": st.session_state.thread_id, "aprobado": True})
            st.session_state.pendiente = None
            st.rerun()
    with col_b:
        if st.button("❌ Rechazar", use_container_width=True):
            api_post("/approve", {"thread_id": st.session_state.thread_id, "aprobado": False})
            st.session_state.pendiente = None
            st.rerun()

# Entrada del usuario
mensaje = st.chat_input("Pregunta sobre residuos, puntos limpios, reciclaje…")
if mensaje:
    with st.chat_message("user"):
        st.markdown(mensaje)
    with st.chat_message("assistant"):
        with st.spinner("Pensando…"):
            try:
                r = api_post(
                    "/ask",
                    {
                        "pregunta": mensaje,
                        "thread_id": st.session_state.thread_id,
                        "auto_aprobar": False,   # para ejercer el HITL a mano
                    },
                ).json()
            except Exception as e:
                st.error(f"Error llamando a la API: {e}")
                st.stop()

        st.markdown(r.get("respuesta", "(sin respuesta)"))
        if r.get("pendiente_hitl"):
            st.session_state.pendiente = r.get("respuesta", "")
    st.rerun()
