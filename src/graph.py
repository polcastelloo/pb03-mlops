# =========================================================
# GRAFO MULTIAGENTE (LangGraph)
# =========================================================
#
#   START → supervisor ─┬─ especialista_normativa ─┐
#                       ├─ especialista_servicios ─┤→ supervisor → …
#                       └─ sintetizar ─────────────┘
#                                 │ FINISH
#                                 ▼
#                      aplicar (interrupt_before) → END
#
# - El supervisor (LLM, con fallback en Python) elige el
#   siguiente especialista o FINISH.
# - Los especialistas usan tools SOLO a través de la allowlist.
# - sintetizar prepara respuesta + plan para el humano.
# - aplicar solo corre tras la decisión humana (HITL).
# =========================================================

import json
import re

from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import MemorySaver

from config import (
    MAX_ITER,
    MAX_STEPS,
    KEYWORDS_SERVICIOS,
    KEYWORDS_NORMATIVA,
)
from src.state import EstadoGrafo
from src.tools import ejecutar_tool
from src.llm import chat


# =========================================================
# SUPERVISOR
# =========================================================

def _roles_necesarios(mensaje: str, tiene_imagen: bool) -> list:
    """
    Decide en Python QUÉ especialistas necesita la petición, por
    palabras clave. Garantiza la cobertura: si el usuario pregunta
    por el QUÉ y por el DÓNDE, se cubren los dos (≥2 especialistas).
    Orden: normativa (QUÉ) antes que servicios (DÓNDE/CUÁNDO).
    """
    texto = (mensaje or "").lower()
    servicios_hit = any(k in texto for k in KEYWORDS_SERVICIOS)
    normativa_hit = any(k in texto for k in KEYWORDS_NORMATIVA) or tiene_imagen

    necesarios = []
    if normativa_hit:
        necesarios.append("normativa")
    if servicios_hit:
        necesarios.append("servicios")

    # Si no hay señal clara, por defecto normativa.
    if not necesarios:
        necesarios = ["normativa"]
    return necesarios


def _elegir_rol_llm(state: dict, pendientes: list) -> str:
    """
    El LLM elige el ORDEN entre los especialistas pendientes.
    Devuelve '' si no da algo válido (entonces se usa el primero).
    """
    if len(pendientes) == 1:
        return pendientes[0]

    prompt = f"""Eres el SUPERVISOR de un asistente de residuos de Madrid.
Quedan por actuar estos especialistas: {pendientes}.
- NORMATIVA explica QUÉ hacer con un residuo (cómo/dónde reciclar).
- SERVICIOS dice DÓNDE y CUÁNDO (punto limpio, dirección, horario).
¿Cuál debería actuar primero? Responde SOLO con una palabra.

Mensaje del usuario: {state.get('mensaje','')}

Palabra:"""

    salida = chat(prompt, temperature=0).strip().lower()
    if "normativa" in salida:
        return "normativa"
    if "servicio" in salida:
        return "servicios"
    return ""


def supervisor(state: EstadoGrafo) -> dict:
    """
    Decide el siguiente paso.

    El CÓDIGO garantiza qué roles hacen falta y el tope de
    iteraciones (el cierre NO lo decide solo el LLM). El LLM solo
    elige el orden entre los especialistas pendientes.
    """
    iteraciones = state.get("iteraciones", 0) + 1
    roles_hechos = state.get("roles_hechos", [])

    # Tope duro en Python.
    if iteraciones > MAX_ITER:
        return {"rol": "FINISH", "iteraciones": iteraciones}

    necesarios = _roles_necesarios(
        state.get("mensaje", ""),
        bool(state.get("imagen", "")),
    )
    pendientes = [r for r in necesarios if r not in roles_hechos]

    # Todo lo necesario ya se ha hecho -> cerrar.
    if not pendientes:
        return {"rol": "FINISH", "iteraciones": iteraciones}

    # El LLM elige el orden; si falla, el primero pendiente.
    rol = _elegir_rol_llm(state, pendientes)
    if rol not in pendientes:
        rol = pendientes[0]

    return {"rol": rol, "iteraciones": iteraciones}


def _router_supervisor(state: EstadoGrafo) -> str:
    """Traduce el rol elegido al nombre del nodo siguiente."""
    rol = state.get("rol", "FINISH")
    if rol == "normativa":
        return "especialista_normativa"
    if rol == "servicios":
        return "especialista_servicios"
    return "sintetizar"


# =========================================================
# TOOLS PROPUESTAS POR EL LLM (con fallback determinista)
# =========================================================

def _proponer_tools(rol: str, mensaje: str, tiene_imagen: bool) -> list:
    """
    El LLM PROPONE qué tools usar (lista de {tool, args}).
    Si falla, se usa un plan determinista por rol.
    Siempre pasará luego por la allowlist antes de ejecutarse.
    """
    if rol == "normativa":
        tools_rol = ["rag_ask", "describir_imagen"]
    else:
        tools_rol = ["buscar_punto_limpio", "hora_actual"]

    prompt = f"""Eres el especialista '{rol}' de un asistente de residuos de Madrid.
Tienes estas tools disponibles: {tools_rol}.
Devuelve SOLO un JSON (lista) con las tools a llamar y sus argumentos.
Ejemplo: [{{"tool": "rag_ask", "args": {{"consulta": "..."}}}}]

Mensaje del usuario: {mensaje}
¿Hay imagen adjunta?: {tiene_imagen}

JSON:"""

    salida = chat(prompt, temperature=0)
    plan = _parsear_json_lista(salida)
    if plan:
        return plan

    # ---- Fallback determinista ----
    if rol == "normativa":
        plan = []
        if tiene_imagen:
            plan.append({"tool": "describir_imagen", "args": {}})
        plan.append({"tool": "rag_ask", "args": {"consulta": mensaje}})
        return plan
    else:
        return [
            {"tool": "hora_actual", "args": {}},
            {"tool": "buscar_punto_limpio", "args": {}},
        ]


def _parsear_json_lista(texto: str) -> list:
    """Extrae una lista JSON de la salida del LLM, o [] si no hay."""
    if not texto:
        return []
    m = re.search(r"\[.*\]", texto, re.DOTALL)
    if not m:
        return []
    try:
        data = json.loads(m.group(0))
        return data if isinstance(data, list) else []
    except Exception:
        return []


# =========================================================
# ESPECIALISTA: NORMATIVA  (QUÉ hacer — RAG + multimodal)
# =========================================================

def especialista_normativa(state: EstadoGrafo) -> dict:
    mensaje = state.get("mensaje", "")
    imagen = state.get("imagen", "")
    traza = list(state.get("traza", []))
    descripcion_img = ""

    plan = _proponer_tools("normativa", mensaje, bool(imagen))

    respuesta_rag = ""
    for paso in plan[:MAX_STEPS]:
        nombre = paso.get("tool")
        args = paso.get("args", {}) or {}

        # Completamos args que el código conoce mejor que el LLM.
        if nombre == "describir_imagen" and imagen:
            args.setdefault("ruta", imagen)
        if nombre == "rag_ask":
            args.setdefault("consulta", mensaje)
            # Si hubo imagen, enriquecemos la consulta.
            if descripcion_img:
                args["consulta"] = f"{mensaje} (imagen: {descripcion_img})"

        entrada = ejecutar_tool(nombre, args)
        traza.append(entrada)

        if entrada["status"] == "ok":
            if nombre == "describir_imagen":
                descripcion_img = entrada["resultado"].get("descripcion", "")
            if nombre == "rag_ask":
                respuesta_rag = entrada["resultado"].get("respuesta", "")

    partes = []
    if descripcion_img:
        partes.append(f"Imagen analizada: {descripcion_img}")
    if respuesta_rag:
        partes.append(f"Normativa: {respuesta_rag}")
    nota = " | ".join(partes) if partes else "Sin información de normativa."

    return {
        "notas": list(state.get("notas", [])) + [nota],
        "roles_hechos": list(state.get("roles_hechos", [])) + ["normativa"],
        "traza": traza,
    }


# =========================================================
# ESPECIALISTA: SERVICIOS  (DÓNDE / CUÁNDO — API + hora)
# =========================================================

DISTRITOS = (
    "centro", "chamberí", "chamberi", "retiro", "villaverde",
    "carabanchel", "salamanca", "tetuán", "tetuan", "chamartín",
    "chamartin", "arganzuela", "latina", "usera", "moratalaz",
)


def _extraer_distrito(mensaje: str) -> str:
    texto = (mensaje or "").lower()
    for d in DISTRITOS:
        if d in texto:
            return d
    return ""


def _esta_abierto(horario: dict, hora_info: dict) -> str:
    """Comprueba si un punto está abierto AHORA según su horario."""
    if not horario or not hora_info:
        return "horario no disponible"

    dia = hora_info["dia_semana"]
    hora_num = hora_info["hora_num"] + hora_info["minuto"] / 60

    if dia in ("sábado", "sabado"):
        franja = horario.get("S", "cerrado")
    elif dia == "domingo":
        franja = horario.get("D", "cerrado")
    else:
        franja = horario.get("L-V", "cerrado")

    if franja == "cerrado":
        return "cerrado ahora"

    try:
        ini, fin = franja.split("-")
        h_ini = int(ini.split(":")[0]) + int(ini.split(":")[1]) / 60
        h_fin = int(fin.split(":")[0]) + int(fin.split(":")[1]) / 60
        return "abierto ahora" if h_ini <= hora_num <= h_fin else "cerrado ahora"
    except Exception:
        return "horario no disponible"


def especialista_servicios(state: EstadoGrafo) -> dict:
    mensaje = state.get("mensaje", "")
    traza = list(state.get("traza", []))

    plan = _proponer_tools("servicios", mensaje, False)

    hora_info = {}
    api_res = {}
    for paso in plan[:MAX_STEPS]:
        nombre = paso.get("tool")
        args = paso.get("args", {}) or {}

        if nombre == "buscar_punto_limpio":
            args.setdefault("distrito", _extraer_distrito(mensaje))

        entrada = ejecutar_tool(nombre, args)
        traza.append(entrada)

        if entrada["status"] == "ok":
            if nombre == "hora_actual":
                hora_info = entrada["resultado"]
            if nombre == "buscar_punto_limpio":
                api_res = entrada["resultado"]

    # Construimos la nota con el primer punto limpio y si está abierto.
    resultados = api_res.get("resultados", []) if api_res else []
    if resultados:
        p = resultados[0]
        estado = _esta_abierto(p.get("horario", {}), hora_info)
        nombre = p.get("nombre", "Punto limpio")
        distrito = p.get("distrito", "")
        direccion = p.get("direccion", "")
        nota = (
            f"Punto limpio: {nombre} ({distrito}), "
            f"{direccion}. Estado: {estado}. "
            f"Fuente datos: {api_res.get('fuente', 'desconocida')}."
        )
    else:
        nota = "No se han encontrado puntos limpios para esa consulta."

    return {
        "notas": list(state.get("notas", [])) + [nota],
        "roles_hechos": list(state.get("roles_hechos", [])) + ["servicios"],
        "traza": traza,
    }


# =========================================================
# SINTETIZAR  (une notas -> respuesta + plan para el humano)
# =========================================================

def sintetizar(state: EstadoGrafo) -> dict:
    mensaje = state.get("mensaje", "")
    notas = state.get("notas", [])

    # Plan en viñetas: lo que se ha hecho (para que el humano lo apruebe).
    plan = [f"Consultado: {rol}" for rol in state.get("roles_hechos", [])]
    plan.append("Entregar la respuesta al ciudadano")

    # Respuesta redactada: LLM si se puede, si no, unir notas.
    texto_notas = "\n".join(f"- {n}" for n in notas) if notas else "(sin notas)"
    prompt = f"""Eres un asistente de residuos de Madrid. Redacta una respuesta
clara y breve (máximo 150 palabras) al ciudadano, usando SOLO estas notas de
los especialistas. No inventes datos que no estén en las notas.

Pregunta del ciudadano: {mensaje}

Notas:
{texto_notas}

Respuesta:"""

    respuesta = chat(prompt, temperature=0.2)
    if not respuesta:
        # Fallback sin LLM: unimos las notas directamente.
        respuesta = (
            "Esto es lo que he encontrado:\n" + texto_notas
            if notas
            else "No he podido encontrar información para tu consulta."
        )

    return {"respuesta": respuesta, "plan": plan}


# =========================================================
# APLICAR  (solo tras decisión humana — HITL)
# =========================================================

def aplicar(state: EstadoGrafo) -> dict:
    """
    Nodo posterior al HITL. El grafo se PARA antes de este nodo
    (interrupt_before=['aplicar']). Solo se ejecuta cuando el
    humano ha fijado 'decision' y se reanuda el grafo.
    """
    decision = state.get("decision", "")

    if decision == "aprobado":
        return {"done": True}

    if decision == "rechazado":
        # Rechazo: no se cierra; se permite pedir otra cosa.
        return {
            "done": False,
            "respuesta": "",
            "plan": [],
            "notas": [],
            "roles_hechos": [],
            "iteraciones": 0,
        }

    # Sin decisión explícita: no cerramos.
    return {"done": False}


# =========================================================
# CONSTRUCCIÓN DEL GRAFO
# =========================================================

def build_graph():
    """Construye y compila el grafo con checkpointer + HITL."""
    g = StateGraph(EstadoGrafo)

    g.add_node("supervisor", supervisor)
    g.add_node("especialista_normativa", especialista_normativa)
    g.add_node("especialista_servicios", especialista_servicios)
    g.add_node("sintetizar", sintetizar)
    g.add_node("aplicar", aplicar)

    g.add_edge(START, "supervisor")
    g.add_conditional_edges(
        "supervisor",
        _router_supervisor,
        {
            "especialista_normativa": "especialista_normativa",
            "especialista_servicios": "especialista_servicios",
            "sintetizar": "sintetizar",
        },
    )
    g.add_edge("especialista_normativa", "supervisor")
    g.add_edge("especialista_servicios", "supervisor")
    g.add_edge("sintetizar", "aplicar")
    g.add_edge("aplicar", END)

    return g.compile(
        checkpointer=MemorySaver(),
        interrupt_before=["aplicar"],
    )
