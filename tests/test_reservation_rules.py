from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy.orm import Session, sessionmaker

from app.application.comun import ErrorCasoUso
from app.application.reglas_reserva import asegurar_sin_cruces
from app.infrastructure.modelos import EstadoReserva, Reserva


def test_confirmed_reservations_use_half_open_intervals(
    session_factory: sessionmaker[Session],
    flujo_basico: dict[str, str],
) -> None:
    inicio = datetime.now(UTC) + timedelta(days=2)
    fin = inicio + timedelta(hours=2)
    with session_factory.begin() as sesion:
        sesion.add(
            Reserva(
                solicitante_id=int(flujo_basico["solicitante"]),
                unidad_id=int(flujo_basico["unidad"]),
                inicio=inicio,
                fin=fin,
                uso_previsto="Intervalo semiabierto",
                estado=EstadoReserva.CONFIRMADA,
            )
        )
        sesion.flush()
        asegurar_sin_cruces(sesion, int(flujo_basico["unidad"]), fin, fin + timedelta(hours=1))
        with pytest.raises(ErrorCasoUso, match="se cruza"):
            asegurar_sin_cruces(
                sesion,
                int(flujo_basico["unidad"]),
                inicio + timedelta(minutes=30),
                fin + timedelta(minutes=30),
            )
