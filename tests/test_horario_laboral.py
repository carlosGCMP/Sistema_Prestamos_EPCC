from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient

from app.api import reservas as reservas_api
from app.application import catalogo, prestamos, reservas
from app.infrastructure import modelos_reservas


@pytest.mark.parametrize(
    ("inicio", "fin", "detalle"),
    [
        ("23T07:00", "23T19:00", None),
        ("23T06:59", "23T10:00", "Retiro: el horario de atención"),
        ("23T09:00", "23T19:01", "Devolución: el horario de atención"),
        ("21T07:00", "21T10:00", "Retiro: el horario de atención"),
        ("22T07:00", "22T10:00", "Retiro: el horario de atención"),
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
        "max_same_day_minutes": 720,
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
        "starts_at": "2026-11-23T18:00:00-05:00",
        "ends_at": "2026-11-23T19:00:00-05:00",
    }
    jornada = client.get(
        ruta, headers=alumno, params={**parametros, "day": "2026-11-24", "minutes": 720}
    )
    assert jornada.json() == [
        {
            "starts_at": "2026-11-24T07:00:00-05:00",
            "ends_at": "2026-11-24T19:00:00-05:00",
        }
    ]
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
    viernes = datetime(2026, 11, 20, 7, tzinfo=lima)
    lunes = datetime(2026, 11, 23, 19, tzinfo=lima)
    admin = {"Authorization": flujo_basico["admin"]}
    alumno = {"Authorization": flujo_basico["estudiante"]}
    monkeypatch.setattr(reservas, "ahora", lambda: viernes - timedelta(minutes=15))
    reserva = client.post(
        "/reservations",
        headers=alumno,
        json={
            "unit_id": flujo_basico["unidad"],
            "starts_at": viernes.isoformat(),
            "ends_at": lunes.replace(hour=7).isoformat(),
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
        "due_at": viernes.replace(hour=19).isoformat(),
        "use_mode": "RETIRO",
        "delivered_condition": "Operativa",
    }
    sabado = viernes.replace(day=21)
    monkeypatch.setattr(prestamos, "ahora", lambda: viernes - timedelta(minutes=1))
    assert client.post("/loans", headers=admin, json=entrega).status_code == 409
    monkeypatch.setattr(prestamos, "ahora", lambda: sabado)
    assert (
        client.post(
            "/loans", headers=admin, json={**entrega, "due_at": lunes.replace(hour=7).isoformat()}
        ).status_code
        == 422
    )
    monkeypatch.setattr(prestamos, "ahora", lambda: viernes)
    assert (
        client.post(
            "/loans",
            headers=admin,
            json={**entrega, "due_at": viernes.replace(hour=19, minute=1).isoformat()},
        ).status_code
        == 422
    )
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
    monkeypatch.setattr(prestamos, "ahora", lambda: lunes + timedelta(minutes=1))
    assert client.post(ruta, headers=admin, json=devolucion).status_code == 422
    monkeypatch.setattr(prestamos, "ahora", lambda: lunes)
    assert client.post(ruta, headers=admin, json=devolucion).status_code == 200
    resultado = client.get("/inventory/availability", headers=alumno, params=siguiente_turno)
    assert [unidad["id"] for unidad in resultado.json()] == [flujo_basico["unidad"]]


@pytest.mark.parametrize(("hora", "estado"), [(16, 200), (20, 422)])
def test_confirmar_para_retiro_ahora(
    client: TestClient,
    flujo_basico: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
    hora: int,
    estado: int,
) -> None:
    lima = ZoneInfo("America/Lima")
    momento = datetime(2026, 11, 23, hora, 5, 30, tzinfo=lima)
    turno = datetime(2026, 11, 24, 10, tzinfo=lima)
    duracion = timedelta(minutes=30)
    for modulo in (reservas, reservas_api, prestamos, modelos_reservas):
        monkeypatch.setattr(modulo, "ahora", lambda: momento.astimezone(UTC))
    admin = {"Authorization": flujo_basico["admin"]}
    alumno = {"Authorization": flujo_basico["estudiante"]}
    creada = client.post(
        "/reservations",
        headers=alumno,
        json={
            "unit_id": flujo_basico["unidad"],
            "starts_at": turno.isoformat(),
            "ends_at": (turno + duracion).isoformat(),
            "intended_use": "Práctica de retiro inmediato",
        },
    )
    assert creada.status_code == 201, creada.text
    reserva = creada.json()
    ruta = f"/reservations/{reserva['id']}/decision"
    decision = {"confirm": True, "pickup_now": True}
    assert client.post(ruta, headers=alumno, json=decision).status_code == 403
    confirmada = client.post(ruta, headers=admin, json=decision)
    assert confirmada.status_code == estado, confirmada.text
    if estado == 422:
        assert "horario de atención" in confirmada.json()["detail"]
        assert client.get("/reservations", headers=admin).json() == [reserva]
        return

    aprobada = confirmada.json()
    assert aprobada["operational_state"] == "EN_CURSO"
    assert datetime.fromisoformat(aprobada["starts_at"]) == momento
    assert datetime.fromisoformat(aprobada["ends_at"]) == momento + duracion
    assert client.get("/reservations?phase=EN_CURSO", headers=admin).json() == [aprobada]
    entrega = client.post(
        "/loans",
        headers=admin,
        json={
            "origin_reservation_id": reserva["id"],
            "due_at": aprobada["ends_at"],
            "use_mode": "RETIRO",
            "delivered_condition": "Operativa",
        },
    )
    assert entrega.status_code == 201, entrega.text
    assert client.get("/inventory/units", headers=admin).json()[0]["state"] == "PRESTADA"
    devolucion = client.post(
        f"/loans/{entrega.json()['id']}/return",
        headers=admin,
        json={"condition": "Operativa", "disposition": "DISPONIBLE"},
    )
    assert devolucion.status_code == 200, devolucion.text
    assert devolucion.json()["state"] == "DEVUELTO"
    assert client.get("/inventory/units", headers=admin).json()[0]["state"] == "DISPONIBLE"


def test_retiro_ahora_con_cruce_conserva_el_turno_original(
    client: TestClient, flujo_basico: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    lima = ZoneInfo("America/Lima")
    momento = datetime(2026, 11, 23, 9, tzinfo=lima)
    monkeypatch.setattr(reservas, "ahora", lambda: momento)
    admin = {"Authorization": flujo_basico["admin"]}
    alumno = {"Authorization": flujo_basico["estudiante"]}
    solicitudes = []
    for hora in (10, 11):
        respuesta = client.post(
            "/reservations",
            headers=alumno,
            json={
                "unit_id": flujo_basico["unidad"],
                "starts_at": momento.replace(hour=hora).isoformat(),
                "ends_at": momento.replace(hour=hora + 1).isoformat(),
                "intended_use": "Práctica con horarios consecutivos",
            },
        )
        assert respuesta.status_code == 201, respuesta.text
        solicitudes.append(respuesta.json())
    ocupada, pendiente = solicitudes
    confirmada = client.post(
        f"/reservations/{ocupada['id']}/decision", headers=admin, json={"confirm": True}
    )
    assert confirmada.status_code == 200, confirmada.text

    momento = momento.replace(minute=30, second=15)
    ruta = f"/reservations/{pendiente['id']}/decision"
    inmediato = client.post(ruta, headers=admin, json={"confirm": True, "pickup_now": True})
    assert inmediato.status_code == 409
    detalle = inmediato.json()["detail"]
    assert "intervalo propuesto (23/11/2026 de 09:30:15 a 10:30:15)" in detalle
    assert f"reserva confirmada #{ocupada['id']} (23/11/2026 de 10:00 a 11:00)" in detalle
    assert "Horas de Lima. La solicitud sigue pendiente para su turno original." in detalle
    filas = client.get("/reservations", headers=admin).json()
    assert {fila["id"]: fila["state"] for fila in filas} == {
        ocupada["id"]: "CONFIRMADA",
        pendiente["id"]: "PENDIENTE",
    }
    normal = client.post(ruta, headers=admin, json={"confirm": True})
    assert normal.status_code == 200, normal.text
    assert normal.json()["starts_at"] == pendiente["starts_at"]
    assert normal.json()["ends_at"] == pendiente["ends_at"]
