# =========================================================
# TOOL AUXILIAR: hora_actual
# =========================================================
# Determinista y simple. No usa LLM ni red.
# Útil en el dominio: permite saber si un punto limpio está
# abierto AHORA.
# =========================================================

from datetime import datetime

DIAS = [
    "lunes", "martes", "miércoles", "jueves",
    "viernes", "sábado", "domingo",
]


def hora_actual() -> dict:
    """
    Devuelve la fecha y hora actuales de forma estructurada.

    Returns
    -------
    dict: { iso, fecha, hora, dia_semana, hora_num, minuto }
    """
    ahora = datetime.now()
    return {
        "iso": ahora.isoformat(timespec="seconds"),
        "fecha": ahora.strftime("%d/%m/%Y"),
        "hora": ahora.strftime("%H:%M"),
        "dia_semana": DIAS[ahora.weekday()],
        "hora_num": ahora.hour,
        "minuto": ahora.minute,
    }


if __name__ == "__main__":
    print(hora_actual())
