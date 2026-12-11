# =========================================================
# CONTRATO DEL AGENTE
# =========================================================
# Mismo contrato para CLI y Streamlit (ambos son clientes):
#
#   procesar_turno(mensaje, thread_id)  -> plan + pausa HITL
#   aprobar_plan(thread_id)             -> done=True
#   rechazar_plan(thread_id)            -> permite continuar
#
# El grafo se compila UNA vez: el MemorySaver conserva el
# estado por thread_id mientras viva el proceso.
# =========================================================

from src.graph import build_graph
from src.state import estado_inicial

_GRAFO = build_graph()


def _config(thread_id: str) -> dict:
    return {"configurable": {"thread_id": thread_id}}


def procesar_turno(mensaje: str, thread_id: str = "cli", imagen: str = "") -> dict:
    """
    Procesa un mensaje del usuario. El grafo recorre supervisor
    + especialistas + sintetizar y se PARA antes de 'aplicar'
    (HITL). Devuelve el plan a la espera de aprobación.
    """
    entrada = estado_inicial(mensaje, imagen)
    estado = _GRAFO.invoke(entrada, _config(thread_id))

    snap = _GRAFO.get_state(_config(thread_id))
    pendiente_hitl = "aplicar" in (snap.next or ())

    return {
        "respuesta": estado.get("respuesta", ""),
        "plan": estado.get("plan", []),
        "traza": estado.get("traza", []),
        "pendiente_hitl": pendiente_hitl,
        "done": estado.get("done", False),
    }


def aprobar_plan(thread_id: str = "cli") -> dict:
    """Fija decisión 'aprobado' y reanuda: ejecuta 'aplicar'."""
    _GRAFO.update_state(_config(thread_id), {"decision": "aprobado"})
    estado = _GRAFO.invoke(None, _config(thread_id))
    return {
        "done": estado.get("done", False),
        "respuesta": estado.get("respuesta", ""),
    }


def rechazar_plan(thread_id: str = "cli") -> dict:
    """Fija decisión 'rechazado' y reanuda: resetea para continuar."""
    _GRAFO.update_state(_config(thread_id), {"decision": "rechazado"})
    estado = _GRAFO.invoke(None, _config(thread_id))
    return {"done": estado.get("done", False)}


# =========================================================
# UTILIDAD: traza legible
# =========================================================

def formatear_traza(traza: list) -> str:
    """Convierte la traza de tools en texto legible (debug)."""
    if not traza:
        return "(sin llamadas a tools)"
    lineas = []
    for t in traza:
        lineas.append(
            f"[{t['status']}] {t['tool']} args={t['args']} "
            f"-> {t.get('preview', '')}"
        )
    return "\n".join(lineas)


# =========================================================
# DEMO (scripted) — para la CLI y la presentación
# =========================================================

def run_demo(thread_id: str = "demo") -> None:
    """
    Demostración automática del flujo completo:
      1. Pregunta mixta (normativa + servicios) -> plan -> aprobar.
      2. Pregunta fuera de dominio -> abstención.
    """
    print("=" * 64)
    print("DEMO — Asistente de residuos de Madrid (multiagente + HITL)")
    print("=" * 64)

    # --- Caso 1: normativa + servicios ---
    msg1 = "¿Cómo reciclo el aceite usado y dónde hay un punto limpio en Retiro?"
    print(f"\n[Usuario] {msg1}\n")
    r1 = procesar_turno(msg1, thread_id=thread_id)
    print("[Traza de tools]")
    print(formatear_traza(r1["traza"]))
    print("\n[Plan propuesto]")
    for p in r1["plan"]:
        print(f"  • {p}")
    print(f"\n[Respuesta]\n{r1['respuesta']}")
    print(f"\n[HITL] Pendiente de aprobación: {r1['pendiente_hitl']}")

    # Auto-aprobamos en la demo.
    ap = aprobar_plan(thread_id=thread_id)
    print(f"[HITL] Aprobado -> done={ap['done']}")

    # --- Caso 2: fuera de dominio (abstención) ---
    msg2 = "¿Cómo renuevo mi DNI?"
    print(f"\n{'-' * 64}")
    print(f"\n[Usuario] {msg2}\n")
    r2 = procesar_turno(msg2, thread_id=thread_id + "_2")
    print("[Traza de tools]")
    print(formatear_traza(r2["traza"]))
    print(f"\n[Respuesta]\n{r2['respuesta']}")
    print(f"\n[HITL] Pendiente de aprobación: {r2['pendiente_hitl']}")

    # --- Caso 3: multimodal (foto de un residuo) ---
    from config import IMAGEN_DEMO

    msg3 = "¿En qué contenedor va esto que sale en la foto?"
    print(f"\n{'-' * 64}")
    print(f"\n[Usuario] {msg3}  (imagen: {IMAGEN_DEMO.name})\n")
    r3 = procesar_turno(msg3, thread_id=thread_id + "_3", imagen=str(IMAGEN_DEMO))
    print("[Traza de tools]")
    print(formatear_traza(r3["traza"]))
    print(f"\n[Respuesta]\n{r3['respuesta']}")
    print(f"\n[HITL] Pendiente de aprobación: {r3['pendiente_hitl']}")
    print("\n(demostración terminada)")
