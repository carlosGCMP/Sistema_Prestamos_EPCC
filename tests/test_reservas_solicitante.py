"""El nombre de la reserva procede de su solicitante, sin exponer otras reservas."""

from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.application import reservas
from app.infrastructure.modelos import Persona, Rol

INICIO = datetime(2026, 11, 23, 14, tzinfo=UTC)  # Lunes, 09:00 en Lima.


@pytest.fixture(autouse=True)
def reloj_reservas(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(reservas, "ahora", lambda: INICIO - timedelta(days=1))


def solicitar(client: TestClient, token: str, unidad: str) -> dict:
    inicio = INICIO
    respuesta = client.post(
        "/reservations",
        headers={"Authorization": token},
        json={
            "unit_id": unidad,
            "starts_at": inicio.isoformat(),
            "ends_at": (inicio + timedelta(hours=1)).isoformat(),
            "intended_use": "Estudio",
        },
    )
    assert respuesta.status_code == 201, respuesta.text
    return respuesta.json()


def test_nombre_correcto_con_ids_distintos_y_privacidad_de_reservas(
    client: TestClient,
    flujo_basico: dict[str, str],
    session_factory: sessionmaker[Session],
) -> None:
    admin = {"Authorization": flujo_basico["admin"]}
    solicitar(client, flujo_basico["estudiante"], flujo_basico["unidad"])
    # Una persona sin cuenta hace que id_persona e id_solicitante no coincidan.
    with session_factory.begin() as sesion:
        sesion.add(
            Persona(
                nombres="Otra",
                apellidos="Persona",
                tipo_documento="DEMO",
                numero_documento="OTRA-01",
                correo_institucional="otra@example.test",
                rol=Rol.ADMINISTRATIVO,
                afiliacion="EPCC",
                fecha_inicio=datetime.now(UTC).date(),
            )
        )
    docente = client.post(
        "/people",
        headers=admin,
        json={
            "document_type": "DNI",
            "document_number": "33334444",
            "first_names": "María Elena",
            "last_names": "Pérez Gómez",
            "institutional_email": "docente@example.test",
            "role": "DOCENTE",
            "school_affiliation": "EPCC",
            "start_date": str(datetime.now(UTC).date()),
            "username": "docente",
            "password": "clave-docente-de-prueba",
            "teacher_code": "DOC-NOMBRE-01",
            "specialty": "Computación",
        },
    )
    assert docente.status_code == 201, docente.text
    assert docente.json()["id"] != docente.json()["applicant_id"]
    iniciar_sesion = client.post(
        "/auth/token",
        data={
            "username": "docente",
            "password": "clave-docente-de-prueba",
        },
    )
    assert iniciar_sesion.status_code == 200
    token_docente = "Bearer " + iniciar_sesion.json()["access_token"]
    reserva = solicitar(client, token_docente, flujo_basico["unidad"])
    assert reserva["applicant_name"] == "María Elena Pérez Gómez"
    assert reserva["applicant_id"] == docente.json()["applicant_id"]
    todas = client.get("/reservations", headers=admin).json()
    assert {fila["applicant_name"] for fila in todas} == {
        "Luis Estudiante",
        "María Elena Pérez Gómez",
    }
    propias = client.get("/reservations", headers={"Authorization": token_docente}).json()
    assert len(propias) == 1
    assert propias[0]["applicant_name"] == "María Elena Pérez Gómez"
    estudiante = client.get(
        "/reservations", headers={"Authorization": flujo_basico["estudiante"]}
    ).json()
    assert len(estudiante) == 1 and estudiante[0]["applicant_name"] == "Luis Estudiante"
    assert "institutional_email" not in propias[0]
    assert "password" not in propias[0]


def test_el_nombre_se_conserva_al_desactivar_al_solicitante(
    client: TestClient,
    flujo_basico: dict[str, str],
) -> None:
    reserva = solicitar(client, flujo_basico["estudiante"], flujo_basico["unidad"])
    admin = {"Authorization": flujo_basico["admin"]}
    respuesta = client.post(f"/people/{flujo_basico['persona']}/deactivate", headers=admin)
    assert respuesta.status_code == 200
    filas = client.get("/reservations", headers=admin).json()
    assert filas[0]["id"] == reserva["id"]
    assert filas[0]["applicant_name"] == "Luis Estudiante"
