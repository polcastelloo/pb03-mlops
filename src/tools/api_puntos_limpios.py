# =========================================================
# TOOL API / EXTERNA: buscar_punto_limpio
# =========================================================
# Consulta los puntos limpios de Madrid.
#
# Intenta primero una fuente externa (open data). Si la red
# falla o devuelve algo inesperado, cae en un FALLBACK local
# (data/fallback/puntos_limpios.json). Así el agente nunca se
# queda sin respuesta por un fallo de red  (lo pide el enunciado).
# =========================================================

import json
import re

from config import FALLBACK_DIR

# Endpoint orientativo de open data del Ayuntamiento de Madrid.
# (Si no hay red o cambia el formato, usamos el fallback local.)
URL_OPEN_DATA = (
    "https://datos.madrid.es/egob/catalogo/"
    "200284-0-puntos-limpios-fijos.json"
)

_RUTA_FALLBACK = FALLBACK_DIR / "puntos_limpios.json"


def _cargar_fallback() -> list:
    """Carga la lista local de puntos limpios."""
    with open(_RUTA_FALLBACK, "r", encoding="utf-8") as f:
        return json.load(f)


def _intentar_api() -> list:
    """
    Intenta leer los puntos limpios de la API externa.
    Lanza excepción si no hay red o el formato no es el esperado.
    """
    import urllib.request

    req = urllib.request.Request(
        URL_OPEN_DATA,
        headers={"User-Agent": "pb02-agentes/1.0"},
    )
    with urllib.request.urlopen(req, timeout=5) as resp:
        datos = json.loads(resp.read().decode("utf-8"))

    # El open data real trae una estructura con "@graph".
    registros = datos.get("@graph", datos) if isinstance(datos, dict) else datos
    if not isinstance(registros, list) or not registros:
        raise ValueError("Formato inesperado de la API")
    return registros


def _normalizar(rec: dict) -> dict:
    """
    Lleva cualquier registro (API open data o fallback local) a un
    esquema común, para que el resto del código no dependa del origen.
    """
    # Ya está en nuestro esquema (fallback local).
    if "nombre" in rec:
        return {
            "nombre": rec.get("nombre", "Punto limpio"),
            "distrito": rec.get("distrito", ""),
            "direccion": rec.get("direccion", ""),
            "horario": rec.get("horario", {}),
            "admite": rec.get("admite", []),
        }

    # Esquema open data de Madrid (@graph): campos anidados.
    direccion = ""
    distrito = ""
    addr = rec.get("address") or {}
    if isinstance(addr, dict):
        direccion = addr.get("street-address", "") or ""
        dist = addr.get("district") or {}
        if isinstance(dist, dict):
            distrito = dist.get("title", "") or ""

    nombre = rec.get("title") or rec.get("nombre") or "Punto limpio"

    # El open data suele incluir el distrito dentro del nombre,
    # p. ej. "...Distrito de Arganzuela". Si no vino aparte, lo sacamos.
    if not distrito:
        m = re.search(r"[Dd]istrito de ([A-Za-zÁÉÍÓÚáéíóúÑñ ]+)", nombre)
        if m:
            distrito = m.group(1).strip()

    return {
        "nombre": nombre,
        "distrito": distrito or rec.get("distrito", "") or "",
        "direccion": direccion or rec.get("direccion", "") or "",
        "horario": rec.get("horario") or {},
        "admite": rec.get("admite") or [],
    }


def buscar_punto_limpio(distrito: str = "", residuo: str = "") -> dict:
    """
    Busca puntos limpios, opcionalmente filtrando por distrito
    y/o por el residuo que se quiere depositar.

    Returns
    -------
    dict: { fuente, total, resultados }
        fuente: "api" | "fallback"
    """
    fuente = "fallback"
    try:
        crudos = _intentar_api()
        fuente = "api"
    except Exception:
        crudos = _cargar_fallback()
        fuente = "fallback"

    # Normalizamos todos los registros a un esquema común.
    puntos = [_normalizar(r) for r in crudos if isinstance(r, dict)]

    # Si la API respondió pero sus datos no encajan (sin distrito ni
    # dirección en ningún registro), usamos el fallback local.
    if fuente == "api" and not any(
        p["distrito"] or p["direccion"] for p in puntos
    ):
        puntos = [_normalizar(r) for r in _cargar_fallback()]
        fuente = "fallback"

    distrito = (distrito or "").strip().lower()
    residuo = (residuo or "").strip().lower()

    resultados = []
    for p in puntos:
        # Filtro por distrito
        if distrito and distrito not in str(p.get("distrito", "")).lower():
            continue
        # Filtro por residuo admitido
        if residuo:
            admite = " ".join(p.get("admite", [])).lower()
            if residuo not in admite:
                continue
        resultados.append(p)

    # Si el filtro deja todo fuera, devolvemos la lista completa
    # (mejor dar algo que nada).
    if not resultados:
        resultados = puntos

    return {
        "fuente": fuente,
        "total": len(resultados),
        "resultados": resultados[:5],
    }


if __name__ == "__main__":
    import sys
    dist = sys.argv[1] if len(sys.argv) > 1 else ""
    res = buscar_punto_limpio(distrito=dist)
    print(f"Fuente: {res['fuente']} | total: {res['total']}")
    for p in res["resultados"]:
        print(f"- {p['nombre']} ({p['distrito']}) — {p['direccion']}")
