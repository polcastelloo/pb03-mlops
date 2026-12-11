# =========================================================
# CLIENTE CLI
# =========================================================
#   python main.py            -> modo interactivo (HITL a mano)
#   python main.py demo       -> demostración automática
#   python main.py --auto     -> interactivo con auto-aprobación
#
# El HITL se ejerce a mano: tras cada plan, escribe
#   aprobar  /  rechazar
# =========================================================

import sys

from src.agent import (
    procesar_turno,
    aprobar_plan,
    rechazar_plan,
    formatear_traza,
    run_demo,
)


def _mostrar_resultado(r: dict) -> None:
    print("\n[Traza de tools]")
    print(formatear_traza(r["traza"]))
    print("\n[Plan propuesto]")
    for p in r["plan"]:
        print(f"  • {p}")
    print(f"\n[Respuesta]\n{r['respuesta']}")


def interactivo(auto: bool = False) -> None:
    print("=" * 64)
    print("Asistente de residuos de Madrid — modo interactivo")
    print("Escribe tu consulta. ('salir' para terminar)")
    if not auto:
        print("Tras cada plan: escribe 'aprobar' o 'rechazar'.")
    print("=" * 64)

    turno = 0
    while True:
        try:
            mensaje = input("\n> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nHasta luego.")
            break

        if not mensaje:
            continue
        if mensaje.lower() in ("salir", "exit", "quit"):
            print("Hasta luego.")
            break

        turno += 1
        thread_id = "cli"  # mismo thread => memoria entre turnos

        r = procesar_turno(mensaje, thread_id=thread_id)
        _mostrar_resultado(r)

        if not r["pendiente_hitl"]:
            continue

        # --- HITL ---
        if auto:
            ap = aprobar_plan(thread_id=thread_id)
            print(f"\n[HITL] Auto-aprobado -> done={ap['done']}")
            continue

        while True:
            decision = input("\n[HITL] aprobar / rechazar: ").strip().lower()
            if decision in ("aprobar", "a", "si", "sí"):
                ap = aprobar_plan(thread_id=thread_id)
                print(f"[HITL] Aprobado -> done={ap['done']}")
                break
            if decision in ("rechazar", "r", "no"):
                rechazar_plan(thread_id=thread_id)
                print("[HITL] Rechazado. Puedes reformular tu consulta.")
                break
            print("Responde 'aprobar' o 'rechazar'.")


def main() -> None:
    args = sys.argv[1:]
    if args and args[0] == "demo":
        run_demo()
    else:
        interactivo(auto="--auto" in args)


if __name__ == "__main__":
    main()
