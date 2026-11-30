from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient

from app.api import reservas as reservas_api
from app.application import catalogo, prestamos, reservas


@pytest.mark.parametrize(
    ("inicio", "fin", "detalle"),
    [
        ("23T09:00", "23T18:00", None),
        ("23T08:59", "23T10:00", "Retiro: el horario de atención"),
        ("23T09:00", "23T18:01", "Devolución: el horario de atención"),
        ("21T09:00", "21T10:00", "Retiro: el horario de atención"),
        ("22T09:00", "22T10:00", "Retiro: el horario de atención"),
        ("18T09:00", "18T10:00", "Solicita con 15 minutos de anticipación"),
        ("19T09:00", "19T10:00", "Solicita con 15 minutos de anticipación"),
        ("19T09:01", "19T10:00", "Solicita con 15 minutos de anticipación"),
        ("19T09:15", "19T10:00", None),
        ("23T10:00", "23T10:00", "La devolución debe ser posterior al retiro"),
        ("23T11:00", "23T10:00", "La devolución debe ser posterior al retiro"),
        ("23T10:16", "23T10:17", "La reserva debe durar al menos 15 minutos"),
        ("23T10:16", "23T10:31", None),
        ("20T16:00", "22T16:00", "Devolución: el horario de atención"),
        ("20T16:00", "23T16:00", None),
        ("20T16:00", "23T16:01", "La duración máxima para tu rol es de 3 días corridos"),
    ],
)
def test_horario_reserva(
    client: TestClient,
    flujo_basico: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
    inicio: str,
    fin: str,
    detalle: str | None,
) -> None:
    lima = ZoneInfo("America/Lima")
    monkeypatch.setattr(reservas, "ahora", lambda: datetime(2026, 11, 19, 9, tzinfo=lima))
    monkeypatch.setattr(catalogo, "ahora", reservas.ahora)
    intervalo = {
        "starts_at": f"2026-11-{inicio}:00-05:00",
        "ends_at": f"2026-11-{fin}:00-05:00",
    }
    encabezado = {"Authorization": flujo_basico["estudiante"]}
    disponibles = client.get("/inventory/availability", headers=encabezado, params=intervalo)
    assert disponibles.status_code == (200 if detalle is None else 422), disponibles.text
    if detalle is None:
        assert [unidad["id"] for unidad in disponibles.json()] == [flujo_basico["unidad"]]
    respuesta = client.post(
        "/reservations",
        headers=encabezado,
        json={
            **intervalo,
            "unit_id": flujo_basico["unidad"],
            "intended_use": "Prueba de horario",
        },
    )
    assert respuesta.status_code == (201 if detalle is None else 422), respuesta.text
    if detalle is not None:
        assert disponibles.json()["detail"].startswith(detalle)
        assert respuesta.json() == disponibles.json()


def test_anticipacion_consistente_entre_ambos_modos(
    client: TestClient, flujo_basico: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    lima = ZoneInfo("America/Lima")
    momento = datetime(2026, 11, 23, 10, 16, 30, tzinfo=lima)

    def ahora() -> datetime:
        return momento

    monkeypatch.setattr(catalogo, "ahora", ahora)
    monkeypatch.setattr(reservas, "ahora", ahora)
    monkeypatch.setattr(reservas_api, "ahora", ahora)
    encabezado = {"Authorization": flujo_basico["estudiante"]}
    regla = client.get("/reservations/timing", headers=encabezado).json()
    assert regla == {
        "min_advance_minutes": 15,
        "min_duration_minutes": 15,
        "earliest_start": "2026-11-23T10:32:00-05:00",
    }
    opciones = client.get(
        "/inventory/availability/slots",
        headers=encabezado,
        params={"day": "2026-11-23", "minutes": 60, "item_card_id": flujo_basico["ficha"]},
    )
    assert opciones.status_code == 200
    assert opciones.json()[0]["starts_at"] == "2026-11-23T11:00:00-05:00"
    intervalo = {"starts_at": "2026-11-23T10:17:00-05:00", "ends_at": "2026-11-23T11:00:00-05:00"}
    datos = {**intervalo, "unit_id": flujo_basico["unidad"], "intended_use": "Clase"}
    busqueda = client.get("/inventory/availability", headers=encabezado, params=intervalo)
    solicitud = client.post("/reservations", headers=encabezado, json=datos)
    assert busqueda.status_code == solicitud.status_code == 422
    assert busqueda.json() == solicitud.json()
    assert "10:32" in solicitud.json()["detail"]
    assert (
        client.post(
            "/reservations",
            headers=encabezado,
            json={**datos, "starts_at": regla["earliest_start"]},
        ).status_code
        == 201
    )


def test_horarios_guiados_excluyen_el_pasado_y_las_reservas_confirmadas(
    client: TestClient, flujo_basico: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    lima = ZoneInfo("America/Lima")
    momento = datetime(2026, 11, 23, 9, 15, tzinfo=lima)
    monkeypatch.setattr(reservas, "ahora", lambda: momento)
    monkeypatch.setattr(catalogo, "ahora", lambda: momento)
    alumno = {"Authorization": flujo_basico["estudiante"]}
    admin = {"Authorization": flujo_basico["admin"]}
    ruta = "/inventory/availability/slots"
    parametros = {"day": "2026-11-23", "minutes": 60, "item_card_id": flujo_basico["ficha"]}

    respuesta = client.get(ruta, headers=alumno, params=parametros)
    assert respuesta.status_code == 200, respuesta.text
    horarios = respuesta.json()
    assert horarios[0]["starts_at"] == "2026-11-23T09:30:00-05:00"
    assert horarios[-1] == {
        "starts_at": "2026-11-23T17:00:00-05:00",
        "ends_at": "2026-11-23T18:00:00-05:00",
    }
    assert client.get(ruta, headers=alumno, params={**parametros, "minutes": 14}).status_code == 422
    for dia in ["2026-11-22", "2026-11-28"]:
        invalida = client.get(ruta, headers=alumno, params={**parametros, "day": dia})
        assert invalida.status_code == 422

    horario = horarios[1]
    creada = client.post(
        "/reservations",
        headers=alumno,
        json={**horario, "unit_id": flujo_basico["unidad"], "intended_use": "Clase"},
    )
    assert creada.status_code == 201, creada.text
    decision = client.post(
        f"/reservations/{creada.json()['id']}/decision", headers=admin, json={"confirm": True}
    )
    assert decision.status_code == 200, decision.text
    restantes = client.get(ruta, headers=alumno, params=parametros)
    assert restantes.status_code == 200, restantes.text
    assert restantes.json()[0]["starts_at"] == "2026-11-23T11:00:00-05:00"

    otra = client.post(
        "/inventory/register",
        headers=admin,
        json={
            "item": {"category_id": flujo_basico["categoria"], "name": "Laptop distinta"},
            "unit": {"inventory_code": "EPCC-002", "location": "Laboratorio"},
        },
    )
    assert otra.status_code == 201, otra.text
    assert client.get(ruta, headers=alumno, params=parametros).json() == restantes.json()

    equivalente = client.post(
        "/inventory/register",
        headers=admin,
        json={
            "item": {"category_id": flujo_basico["categoria"], "name": "laptop"},
            "unit": {"inventory_code": "EPCC-003", "location": "Laboratorio"},
        },
    )
    assert equivalente.status_code == 201, equivalente.text
    ejemplares = client.get(
        "/inventory/availability",
        headers=alumno,
        params={**horario, "item_card_id": flujo_basico["ficha"]},
    )
    assert ejemplares.status_code == 200, ejemplares.text
    assert [unidad["id"] for unidad in ejemplares.json()] == [equivalente.json()["id"]]


def test_entrega_y_devolucion_respetan_horario(
    client: TestClient, flujo_basico: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    lima = ZoneInfo("America/Lima")
    viernes = datetime(2026, 11, 20, 16, tzinfo=lima)
    lunes = datetime(2026, 11, 23, 16, tzinfo=lima)
    admin = {"Authorization": flujo_basico["admin"]}
    alumno = {"Authorization": flujo_basico["estudiante"]}
    monkeypatch.setattr(reservas, "ahora", lambda: viernes.replace(hour=15))
    reserva = client.post(
        "/reservations",
        headers=alumno,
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
    monkeypatch.setattr(catalogo, "ahora", lambda: lunes)
    siguiente_turno = {
        "starts_at": lunes.replace(day=24, hour=9).isoformat(),
        "ends_at": lunes.replace(day=24, hour=10).isoformat(),
    }
    assert (
        client.get("/inventory/availability", headers=alumno, params=siguiente_turno).json() == []
    )
    ruta = f"/loans/{abierto.json()['id']}/return"
    devolucion = {"condition": "Operativa", "disposition": "DISPONIBLE"}
    monkeypatch.setattr(prestamos, "ahora", lambda: sabado)
    assert client.post(ruta, headers=admin, json=devolucion).status_code == 422
    monkeypatch.setattr(prestamos, "ahora", lambda: lunes)
    assert client.post(ruta, headers=admin, json=devolucion).status_code == 200
    resultado = client.get("/inventory/availability", headers=alumno, params=siguiente_turno)
    assert [unidad["id"] for unidad in resultado.json()] == [flujo_basico["unidad"]]
