# =========================================================
# API CALLABLE DEL RAG  (lo que faltaba en el PB1)
# =========================================================
# Cierra el pipeline: retrieve -> contexto -> generate,
# con ABSTENCIÓN si no hay evidencia suficiente.
#
# Es la función que la tool del agente (src/tools/rag_tool.py)
# invoca. Usable sin Streamlit:
#
#     from rag.rag_ask import rag_ask
#     print(rag_ask("¿Dónde tiro el aceite usado?"))
# =========================================================

from google.genai import types

from rag.rag_config import (
    CHROMA_COLLECTION_NAME,
    TOP_K,
    DISTANCIA_MAX_RELEVANTE,
    GENERATION_MODEL,
    GENERATION_TEMPERATURE,
)
from rag.gemini_client import crear_cliente_gemini
from rag.index import crear_cliente_chroma
from rag.retrieve import buscar_chunks_relevantes


# ---------------------------------------------------------
# CLIENTE Y COLECCIÓN (se crean una sola vez y se reutilizan)
# ---------------------------------------------------------
_cliente = None
_coleccion = None


def _inicializar():
    """Abre cliente de Gemini y colección de ChromaDB una vez."""
    global _cliente, _coleccion

    if _cliente is None:
        _cliente = crear_cliente_gemini()

    if _coleccion is None:
        chroma = crear_cliente_chroma()
        _coleccion = chroma.get_collection(
            name=CHROMA_COLLECTION_NAME
        )

    return _cliente, _coleccion


# ---------------------------------------------------------
# CONSTRUCCIÓN DEL CONTEXTO
# ---------------------------------------------------------
def _construir_contexto(chunks: list[dict]) -> str:
    """Formatea los chunks recuperados como contexto citable."""
    bloques = []
    for i, chunk in enumerate(chunks, start=1):
        fuente = chunk["metadata"].get("source", "desconocida")
        bloques.append(
            f"[Fragmento {i} | fuente: {fuente}]\n{chunk['text']}"
        )
    return "\n\n".join(bloques)


def _fuentes(chunks: list[dict]) -> list[str]:
    """Lista de fuentes únicas, para poder citarlas."""
    vistas = []
    for chunk in chunks:
        src = chunk["metadata"].get("source")
        if src and src not in vistas:
            vistas.append(src)
    return vistas


# ---------------------------------------------------------
# API PRINCIPAL
# ---------------------------------------------------------
def rag_ask(consulta: str, top_k: int = TOP_K) -> dict:
    """
    Responde una consulta usando el RAG de residuos de Madrid.

    Flujo:
        consulta
          -> retrieve top-k en ChromaDB
          -> ¿hay evidencia? (umbral de distancia)  --NO--> abstención
          -> contexto + generación anclada
          -> respuesta citada

    Returns
    -------
    dict con:
        respuesta   : str
        abstencion  : bool   (True si no hay evidencia / fuera de corpus)
        fuentes     : list[str]
        distancia_min : float | None
        error       : str | None
    """

    # 1. Recuperar (con manejo de fallo de red / API)
    try:
        cliente, coleccion = _inicializar()
        chunks = buscar_chunks_relevantes(
            consulta,
            top_k=top_k,
            client=cliente,
            collection=coleccion,
        )
    except Exception as e:
        return {
            "respuesta": (
                "No he podido consultar la base de conocimiento "
                "en este momento."
            ),
            "abstencion": True,
            "fuentes": [],
            "distancia_min": None,
            "error": str(e),
        }

    # 2. ¿Hay algo?
    if not chunks:
        return {
            "respuesta": (
                "No tengo información sobre eso en la documentación "
                "de residuos de Madrid."
            ),
            "abstencion": True,
            "fuentes": [],
            "distancia_min": None,
            "error": None,
        }

    # 3. Abstención por distancia: si ni el mejor chunk es
    #    relevante, la pregunta está fuera del corpus.
    distancia_min = min(c["distance"] for c in chunks)
    if distancia_min > DISTANCIA_MAX_RELEVANTE:
        return {
            "respuesta": (
                "No tengo información suficiente sobre eso en la "
                "documentación de residuos de Madrid. Te recomiendo "
                "consultar directamente con el Ayuntamiento."
            ),
            "abstencion": True,
            "fuentes": [],
            "distancia_min": distancia_min,
            "error": None,
        }

    # 4. Generación anclada al contexto
    contexto = _construir_contexto(chunks)

    prompt = f"""Eres un asistente sobre gestión de residuos del Ayuntamiento de Madrid.
Responde a la pregunta del ciudadano USANDO ÚNICAMENTE el contexto de abajo.

Reglas:
- Si el contexto no contiene la respuesta, di claramente que no tienes esa
  información en la documentación. No inventes nada.
- Sé breve y concreto (máximo 150 palabras).
- Cuando puedas, indica el tipo de contenedor o el procedimiento exacto.

--- CONTEXTO ---
{contexto}
--- FIN CONTEXTO ---

Pregunta del ciudadano: {consulta}

Respuesta:"""

    try:
        respuesta = cliente.models.generate_content(
            model=GENERATION_MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(
                temperature=GENERATION_TEMPERATURE,
            ),
        )
        texto = (respuesta.text or "").strip()
    except Exception as e:
        return {
            "respuesta": (
                "He encontrado documentación relevante pero no he "
                "podido redactar la respuesta en este momento."
            ),
            "abstencion": False,
            "fuentes": _fuentes(chunks),
            "distancia_min": distancia_min,
            "error": str(e),
        }

    return {
        "respuesta": texto,
        "abstencion": False,
        "fuentes": _fuentes(chunks),
        "distancia_min": distancia_min,
        "error": None,
    }


# ---------------------------------------------------------
# PRUEBA AISLADA (enunciado Parte 2: probar la tool sola)
# ---------------------------------------------------------
if __name__ == "__main__":
    import sys

    pregunta = (
        sys.argv[1]
        if len(sys.argv) > 1
        else "¿Dónde puedo tirar el aceite vegetal usado?"
    )

    resultado = rag_ask(pregunta)

    print(f"\nPregunta: {pregunta}")
    print(f"Abstención: {resultado['abstencion']}")
    print(f"Distancia mínima: {resultado['distancia_min']}")
    print(f"Fuentes: {resultado['fuentes']}")
    print(f"\nRespuesta:\n{resultado['respuesta']}")
    if resultado["error"]:
        print(f"\n[error] {resultado['error']}")
