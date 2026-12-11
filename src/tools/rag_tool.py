# =========================================================
# TOOL RAG: rag_ask
# =========================================================
# Envuelve el RAG completo (residuos_madrid, magnitud PB1)
# para que sea una tool más del agente.
# =========================================================

import os

_FAKE = os.getenv("PB2_FAKE_LLM") == "1"


def rag_ask(consulta: str) -> dict:
    """
    Pregunta al RAG de residuos de Madrid.

    Returns
    -------
    dict: { respuesta, abstencion, fuentes }
    """
    # Modo prueba: no tocamos ChromaDB ni Gemini.
    if _FAKE:
        return {
            "respuesta": (
                "[RAG en modo prueba] El aceite usado se lleva a un "
                "punto limpio en un recipiente cerrado; no se tira al "
                "fregadero ni a ningún contenedor de calle."
            ),
            "abstencion": False,
            "fuentes": ["modo_prueba"],
        }

    # Importación perezosa: solo cargamos el RAG si se usa.
    from rag.rag_ask import rag_ask as _rag_ask

    resultado = _rag_ask(consulta)
    respuesta = resultado["respuesta"]
    # TEMPORAL (diagnóstico): si hubo un error interno, lo mostramos.
    if resultado.get("error"):
        respuesta = f"{respuesta} [DEBUG_ERROR: {resultado['error']}]"
    return {
        "respuesta": respuesta,
        "abstencion": resultado["abstencion"],
        "fuentes": resultado["fuentes"],
    }


if __name__ == "__main__":
    import sys
    q = sys.argv[1] if len(sys.argv) > 1 else "¿Dónde tiro el aceite usado?"
    print(rag_ask(q))
