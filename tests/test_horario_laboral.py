from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient

from app.application import reservas


@pytest.mark.parametrize(
    ("inicio", "fin", "estado"),
    [
        ("23T09:00", "23T18:00", 201),
        ("23T08:59", "23T10:00", 422),
        ("23T09:00", "23T18:01", 422),
        ("21T09:00", "21T10:00", 422),
        ("20T16:00", "22T16:00", 422),
        ("20T16:00", "23T16:00", 201),
    ],
)
def test_horario_reserva(
    client: TestClient,
    flujo_basico: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
    inicio: str,
    fin: str,
    estado: int,
) -> None:
    lima = ZoneInfo("America/Lima")
    monkeypatch.setattr(reservas, "ahora", lambda: datetime(2026, 11, 19, tzinfo=lima))
    respuesta = client.post(
        "/reservations",
        headers={"Authorization": flujo_basico["estudiante"]},
        json={
            "unit_id": flujo_basico["unidad"],
            "starts_at": f"2026-11-{inicio}:00-05:00",
            "ends_at": f"2026-11-{fin}:00-05:00",
            "intended_use": "Prueba de horario",
        },
    )
    assert respuesta.status_code == estado, respuesta.text


def test_entrega_y_devolucion_respetan_horario(
    client: TestClient, flujo_basico: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.application import prestamos

    lima = ZoneInfo("America/Lima")
    viernes = datetime(2026, 11, 20, 16, tzinfo=lima)
    lunes = datetime(2026, 11, 23, 16, tzinfo=lima)
    admin = {"Authorization": flujo_basico["admin"]}
    monkeypatch.setattr(reservas, "ahora", lambda: viernes.replace(hour=15))
    reserva = client.post(
        "/reservations",
        headers={"Authorization": flujo_basico["estudiante"]},
        json={
            "unit_id": flujo_basico["unidad"],
            "starts_at": viernes.isoformat(),
            "ends_at": lunes.isoformat(),
            "intended_use": "Prueba de entrega y devolución",
        },
    ).json()
    assert (
        client.post(
            f"/reservations/{reserva['id']}/decision", headers=admin, json={"confirm": True}
        ).status_code
        == 200
    )
    entrega = {
        "origin_reservation_id": reserva["id"],
        "due_at": lunes.isoformat(),
        "use_mode": "RETIRO",
        "delivered_condition": "Operativa",
    }
    sabado = viernes.replace(day=21)
    monkeypatch.setattr(prestamos, "ahora", lambda: sabado)
    assert client.post("/loans", headers=admin, json=entrega).status_code == 422
    monkeypatch.setattr(prestamos, "ahora", lambda: viernes)
    abierto = client.post("/loans", headers=admin, json=entrega)
    assert abierto.status_code == 201
    ruta = f"/loans/{abierto.json()['id']}/return"
    devolucion = {"condition": "Operativa", "disposition": "DISPONIBLE"}
    monkeypatch.setattr(prestamos, "ahora", lambda: sabado)
    assert client.post(ruta, headers=admin, json=devolucion).status_code == 422
    monkeypatch.setattr(prestamos, "ahora", lambda: lunes)
    assert client.post(ruta, headers=admin, json=devolucion).status_code == 200
