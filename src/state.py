# =========================================================
# ESTADO DEL GRAFO
# =========================================================
# Es el "diccionario" que viaja entre todos los nodos del
# grafo. Cada nodo lee de él y devuelve los campos que cambia.
# =========================================================

from typing import TypedDict


class EstadoGrafo(TypedDict, total=False):
    # --- entrada del turno ---
    mensaje: str              # petición del usuario
    imagen: str               # ruta de imagen (opcional, multimodal)

    # --- control del supervisor ---
    rol: str                  # rol elegido: "normativa" | "servicios" | "FINISH"
    roles_hechos: list        # especialistas que ya han actuado este turno
    iteraciones: int          # vueltas del supervisor (tope = MAX_ITER)

    # --- trabajo de los especialistas ---
    notas: list               # notas producidas por los especialistas

    # --- salida para el humano ---
    respuesta: str            # respuesta redactada por 'sintetizar'
    plan: list                # plan en viñetas, listo para HITL

    # --- HITL ---
    decision: str             # "" | "aprobado" | "rechazado"
    done: bool                # True solo tras aprobación humana

    # --- observabilidad ---
    traza: list               # log de llamadas a tools (nombre, args, status)


def estado_inicial(mensaje: str, imagen: str = "") -> dict:
    """
    Crea el estado de arranque de un turno nuevo.

    Resetea explícitamente los campos de trabajo para que,
    aunque el checkpointer conserve memoria del turno anterior
    (mismo thread_id), cada nuevo mensaje empiece limpio.
    """
    return {
        "mensaje": mensaje,
        "imagen": imagen,
        "rol": "",
        "roles_hechos": [],
        "iteraciones": 0,
        "notas": [],
        "respuesta": "",
        "plan": [],
        "decision": "",
        "done": False,
        "traza": [],
    }
