# =========================================================
# TOOL MULTIMODAL: describir_imagen
# =========================================================
# Imagen -> texto, con Gemini visión.
# En el dominio: el usuario sube una foto de un residuo o de
# un contenedor y la tool lo describe / clasifica.
# =========================================================

import os

from src.llm import vision

PROMPT_VISION = (
    "Eres un asistente de reciclaje de Madrid. Observa la imagen "
    "y describe brevemente qué residuo o contenedor aparece. "
    "Si puedes, indica a qué contenedor correspondería "
    "(amarillo=envases, azul=papel/cartón, verde=vidrio, "
    "marrón=orgánico, gris=resto) o si debe ir a un punto limpio. "
    "Máximo 80 palabras."
)


def describir_imagen(ruta: str) -> dict:
    """
    Describe una imagen de un residuo/contenedor.

    Returns
    -------
    dict: { ok, ruta, descripcion }
    """
    if not ruta or not os.path.exists(ruta):
        return {
            "ok": False,
            "ruta": ruta,
            "descripcion": "No se ha encontrado la imagen indicada.",
        }

    descripcion = vision(PROMPT_VISION, ruta)

    # Fallback si el modelo no responde (sin red / modo prueba).
    if not descripcion:
        descripcion = (
            "[descripción no disponible en este momento] "
            "Sube la foto a un punto limpio o consulta el tipo de "
            "contenedor según el material."
        )

    return {
        "ok": True,
        "ruta": ruta,
        "descripcion": descripcion,
    }


if __name__ == "__main__":
    import sys
    from config import IMAGEN_DEMO

    ruta = sys.argv[1] if len(sys.argv) > 1 else str(IMAGEN_DEMO)
    print(describir_imagen(ruta))
