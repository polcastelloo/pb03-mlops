# =========================================================
# ALLOWLIST + EJECUCIÓN SEGURA DE TOOLS
# =========================================================
# El LLM PROPONE una tool (nombre + args). El CÓDIGO decide:
#   1. ¿está en la allowlist?        (si no -> bloqueada)
#   2. ¿los argumentos son válidos?  (si no -> args_invalidos)
#   3. ejecuta y registra la traza.
#
# Nunca se ejecuta una tool fuera de la allowlist, pase lo que
# pase el LLM. Esta es la capa de seguridad del agente.
# =========================================================

from config import TOOLS_PERMITIDAS

from src.tools.rag_tool import rag_ask
from src.tools.api_puntos_limpios import buscar_punto_limpio
from src.tools.hora_actual import hora_actual
from src.tools.describir_imagen import describir_imagen


# Registro: nombre -> función
_REGISTRO = {
    "rag_ask": rag_ask,
    "buscar_punto_limpio": buscar_punto_limpio,
    "hora_actual": hora_actual,
    "describir_imagen": describir_imagen,
}

# Esquema mínimo de argumentos por tool:
#   claves esperadas y cuáles son obligatorias.
_ESQUEMA_ARGS = {
    "rag_ask": {"requeridos": ["consulta"], "opcionales": []},
    "buscar_punto_limpio": {"requeridos": [], "opcionales": ["distrito", "residuo"]},
    "hora_actual": {"requeridos": [], "opcionales": []},
    "describir_imagen": {"requeridos": ["ruta"], "opcionales": []},
}


def _preview(resultado) -> str:
    """Resumen corto del resultado, para la traza legible."""
    texto = str(resultado)
    return texto[:160] + ("…" if len(texto) > 160 else "")


def _validar_args(nombre: str, args: dict) -> dict:
    """
    Filtra argumentos desconocidos y comprueba los obligatorios.
    Devuelve solo las claves permitidas para esa tool.
    """
    esquema = _ESQUEMA_ARGS[nombre]
    permitidas = set(esquema["requeridos"]) | set(esquema["opcionales"])

    # Nos quedamos solo con las claves que la tool entiende.
    limpios = {k: v for k, v in args.items() if k in permitidas}

    # Comprobamos los obligatorios.
    faltan = [r for r in esquema["requeridos"] if not limpios.get(r)]
    if faltan:
        raise ValueError(f"Faltan argumentos obligatorios: {faltan}")

    return limpios


def ejecutar_tool(nombre: str, args: dict = None) -> dict:
    """
    Ejecuta una tool de forma controlada y devuelve una entrada
    de traza:

        { tool, status, args, preview, resultado, error }

    status: "ok" | "bloqueada" | "args_invalidos" | "error"
    """
    args = args or {}

    # 1. ALLOWLIST
    if nombre not in TOOLS_PERMITIDAS or nombre not in _REGISTRO:
        return {
            "tool": nombre,
            "status": "bloqueada",
            "args": args,
            "preview": "",
            "resultado": None,
            "error": f"Tool '{nombre}' no está en la allowlist.",
        }

    # 2. VALIDACIÓN DE ARGUMENTOS
    try:
        args_validos = _validar_args(nombre, args)
    except Exception as e:
        return {
            "tool": nombre,
            "status": "args_invalidos",
            "args": args,
            "preview": "",
            "resultado": None,
            "error": str(e),
        }

    # 3. EJECUCIÓN
    try:
        resultado = _REGISTRO[nombre](**args_validos)
        return {
            "tool": nombre,
            "status": "ok",
            "args": args_validos,
            "preview": _preview(resultado),
            "resultado": resultado,
            "error": None,
        }
    except Exception as e:
        return {
            "tool": nombre,
            "status": "error",
            "args": args_validos,
            "preview": "",
            "resultado": None,
            "error": str(e),
        }


__all__ = ["ejecutar_tool", "TOOLS_PERMITIDAS"]
