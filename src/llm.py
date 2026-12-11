# =========================================================
# CLIENTE LLM (Gemini)
# =========================================================
# Capa fina sobre google-genai. Centraliza:
#   - autenticación (una vez)
#   - llamada de texto
#   - llamada con visión (multimodal)
#
# Modo PRUEBA: si la variable de entorno PB2_FAKE_LLM=1,
# el LLM no se llama de verdad (devuelve vacío). Sirve para
# probar la ORQUESTACIÓN del grafo sin gastar cuota: los
# nodos caen entonces en sus fallbacks deterministas.
# =========================================================

import os

_cliente = None
_FAKE = os.getenv("PB2_FAKE_LLM") == "1"


def _get_cliente():
    """Crea el cliente de Gemini una sola vez (lazy)."""
    global _cliente
    if _cliente is None:
        from dotenv import load_dotenv
        from google import genai

        load_dotenv()
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            raise ValueError(
                "No se ha encontrado GEMINI_API_KEY. "
                "Configúrala en el archivo .env."
            )
        _cliente = genai.Client(api_key=api_key)
    return _cliente


def chat(prompt: str, temperature: float = 0.2, model: str = None) -> str:
    """
    Pide texto al LLM. Devuelve "" si falla o en modo prueba,
    para que quien llama use su fallback.
    """
    if _FAKE:
        return ""

    from config import MODEL
    from google.genai import types

    try:
        cliente = _get_cliente()
        respuesta = cliente.models.generate_content(
            model=model or MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(temperature=temperature),
        )
        return (respuesta.text or "").strip()
    except Exception:
        # No rompemos el grafo: devolvemos vacío y el nodo
        # decide con su fallback determinista.
        return ""


def vision(prompt: str, ruta_imagen: str, model: str = None) -> str:
    """
    Pide una descripción de una imagen (multimodal).
    Devuelve "" si falla o en modo prueba.
    """
    if _FAKE:
        return ""

    from config import MODEL_VISION
    from google.genai import types

    try:
        cliente = _get_cliente()
        with open(ruta_imagen, "rb") as f:
            datos = f.read()

        # Deducimos el tipo MIME por la extensión.
        mime = "image/png" if ruta_imagen.lower().endswith(".png") else "image/jpeg"

        respuesta = cliente.models.generate_content(
            model=model or MODEL_VISION,
            contents=[
                types.Part.from_bytes(data=datos, mime_type=mime),
                prompt,
            ],
        )
        return (respuesta.text or "").strip()
    except Exception:
        return ""
