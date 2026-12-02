from collections.abc import Generator
from os import getenv

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, inspect, make_url
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.infrastructure.modelos  # noqa: F401
import app.main as main
from app.application.esquemas import AltaPersona
from app.application.usuarios import crear_persona
from app.infrastructure import base_datos
from app.infrastructure.base_datos import Base
from app.infrastructure.modelos import TipoBien


@pytest.fixture
def session_factory() -> Generator[sessionmaker[Session]]:
    pg_url = getenv("EPCC_TEST_POSTGRES_URL")
    if pg_url:
        url = make_url(pg_url)
        if url.drivername != "postgresql+psycopg" or not (url.database or "").startswith(
            "epcc_test_"
        ):
            pytest.fail("Usa una base PostgreSQL temporal con prefijo epcc_test_")
        engine = create_engine(url)
        if inspect(engine).get_table_names():
            engine.dispose()
            pytest.fail("La base PostgreSQL de pruebas debe comenzar vacía")
    else:
        engine = create_engine(
            "sqlite+pysqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )

        @event.listens_for(engine, "connect")
        def activar_claves_foraneas(conexion, _registro):  # type: ignore[no-untyped-def]
            conexion.execute("PRAGMA foreign_keys=ON")

    base_datos.inicializar_base_datos(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False, autoflush=False)
    with factory.begin() as sesion:
        sesion.add(TipoBien(nombre="Tipo de prueba"))
    try:
        yield factory
    finally:
        Base.metadata.drop_all(engine)
        engine.dispose()


@pytest.fixture
def client(
    session_factory: sessionmaker[Session], monkeypatch: pytest.MonkeyPatch
) -> Generator[TestClient]:
    engine = session_factory.kw["bind"]
    # Reutiliza la inicialización y la transacción reales en la base de prueba.
    monkeypatch.setattr(base_datos, "crear_sesion", session_factory)
    monkeypatch.setattr(
        main, "inicializar_base_datos", lambda: base_datos.inicializar_base_datos(engine)
    )
    with TestClient(main.app) as test_client:
        yield test_client


@pytest.fixture
def flujo_basico(client: TestClient, session_factory: sessionmaker[Session]) -> dict[str, str]:
    """Prepara usuarios y catálogo con los mismos contratos que utiliza el navegador."""
    from datetime import date

    from app.infrastructure.modelos import Persona

    with session_factory.begin() as sesion:
        crear_persona(
            sesion,
            AltaPersona(
                tipo_documento="DNI",
                numero_documento="87654321",
                nombres="Ana",
                apellidos="Administradora",
                correo_institucional="admin@example.test",
                rol="PERSONAL_ADMINISTRATIVO",
                es_admin=True,
                afiliacion="EPCC",
                fecha_inicio=date.today(),
                usuario="admin",
                contrasena="clave-administrativa-prueba",
            ),
            None,
        )
    iniciar_sesion = client.post(
        "/auth/token", data={"username": "admin", "password": "clave-administrativa-prueba"}
    )
    assert iniciar_sesion.status_code == 200, iniciar_sesion.text
    admin = "Bearer " + iniciar_sesion.json()["access_token"]
    encabezado = {"Authorization": admin}

    def crear(ruta: str, datos: dict) -> dict:  # type: ignore[type-arg]
        respuesta = client.post(ruta, headers=encabezado, json=datos)
        assert respuesta.status_code == 201, respuesta.text
        return respuesta.json()

    tipo = crear("/inventory/types", {"name": "Informática"})
    categoria = crear("/inventory/categories", {"name": "Portátiles", "item_type_id": tipo["id"]})
    ficha = crear(
        "/inventory/items",
        {"name": "Laptop", "category_id": categoria["id"], "attributes": {"RAM": "8GB"}},
    )
    unidad = crear(
        "/inventory/units",
        {
            "item_card_id": ficha["id"],
            "inventory_code": "EPCC-001",
            "serial_number": "SERIE-001",
            "location": "Laboratorio",
            "custody": "EPCC",
            "condition": "Operativa",
        },
    )
    estudiante = crear(
        "/people",
        {
            "cui": "20260001",
            "document_type": "DNI",
            "document_number": "11223344",
            "first_names": "Luis",
            "last_names": "Estudiante",
            "institutional_email": "estudiante@example.test",
            "role": "ESTUDIANTE",
            "school_affiliation": "EPCC",
            "start_date": str(date.today()),
            "username": "estudiante",
            "password": "clave-estudiantil-prueba",
            "student_code": "20260001",
            "program": "Ciencia de la Computación",
            "semester": 5,
        },
    )
    iniciar_sesion = client.post(
        "/auth/token", data={"username": "estudiante", "password": "clave-estudiantil-prueba"}
    )
    assert iniciar_sesion.status_code == 200, iniciar_sesion.text
    with session_factory() as sesion:
        persona = sesion.get(Persona, int(estudiante["id"]))
        assert persona is not None and persona.solicitante is not None
        solicitante = str(persona.solicitante.id)
    return {
        "admin": admin,
        "estudiante": "Bearer " + iniciar_sesion.json()["access_token"],
        "unidad": unidad["id"],
        "tipo": tipo["id"],
        "categoria": categoria["id"],
        "ficha": ficha["id"],
        "persona": estudiante["id"],
        "solicitante": solicitante,
    }


@pytest.fixture
def sin_horario_laboral(monkeypatch: pytest.MonkeyPatch) -> None:
    """Aísla las reglas previas que usan fechas relativas al reloj de ejecución."""
    from app.application import prestamos, reglas_reserva

    monkeypatch.setattr(reglas_reserva, "validar_horario_laboral", lambda *_: None)
    monkeypatch.setattr(prestamos, "validar_horario_laboral", lambda *_: None)
