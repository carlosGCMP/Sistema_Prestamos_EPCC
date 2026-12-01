"""Límites acordados: días corridos, incluidos sábados, domingos y feriados."""

from datetime import UTC, datetime

DIAS_POR_ROL = {"ESTUDIANTE": 3, "DOCENTE": 7}
MAXIMO_BIENES = 2
MINUTOS_MINIMOS_RESERVA = 15


def ahora() -> datetime:
    return datetime.now(UTC)


def clasificar_reserva(estado: str, inicio: datetime, fin: datetime, instante: datetime) -> str:
    """Distingue el estado guardado de las acciones que permite el horario."""
    if estado == "PENDIENTE" and inicio <= instante:
        return "SIN_REVISION"
    if estado == "CONFIRMADA":
        if fin <= instante:
            return "SIN_ENTREGA"
        return "EN_CURSO" if inicio <= instante else "POR_INICIAR"
    return estado
