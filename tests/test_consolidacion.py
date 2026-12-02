"""Aceptación de cambios por módulo con reloj fijo y datos ficticios."""

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from os import getenv
from re import fullmatch
from threading import Barrier

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.schema import DropIndex

from app.application import catalogo, consultas_prestamos, prestamos, reportes, reservas, usuarios
from app.infrastructure.base_datos import inicializar_base_datos
from app.infrastructure.modelos import (
    EstadoReserva,
    EventoAuditoria,
    PerfilEstudiante,
    Reserva,
    UnidadFisica,
)
from app.infrastructure.modelos_inventario import INDICE_SERIE_UNICA

LUNES = datetime(2026, 11, 23, 14, tzinfo=UTC)


@pytest.fixture(autouse=True)
def reloj(monkeypatch: pytest.MonkeyPatch) -> None:
    for modulo in (reservas, prestamos, catalogo, reportes, usuarios):
        monkeypatch.setattr(modulo, "ahora", lambda: LUNES - timedelta(days=1))


def auth(flujo: dict[str, str], cuenta: str = "admin") -> dict[str, str]:
    return {"Authorization": flujo[cuenta]}


def datos_reserva(flujo: dict[str, str], unidad: str | None = None) -> dict[str, str]:
    return {
        "unit_id": unidad or flujo["unidad"],
        "starts_at": LUNES.isoformat(),
        "ends_at": (LUNES + timedelta(hours=3)).isoformat(),
        "intended_use": "Clase de prueba",
    }


def registrar_otra_unidad(client: TestClient, flujo: dict[str, str]) -> str:
    respuesta = client.post(
        "/inventory/register",
        headers=auth(flujo),
        json={
            "item": {"category_id": flujo["categoria"], "name": "Proyector de prueba"},
            "unit": {
                "inventory_code": "EPCC-PR-02",
                "location": "Laboratorio",
            },
        },
    )
    assert respuesta.status_code == 201, respuesta.text
    return respuesta.json()["id"]


def confirmar_reserva(client: TestClient, flujo: dict[str, str]) -> dict:
    creada = client.post(
        "/reservations", headers=auth(flujo, "estudiante"), json=datos_reserva(flujo)
    )
    assert creada.status_code == 201, creada.text
    r = creada.json()
    aprobada = client.post(
        f"/reservations/{r['id']}/decision", headers=auth(flujo), json={"confirm": True}
    )
    assert aprobada.status_code == 200, aprobada.text
    return r


def entregar(client: TestClient, flujo: dict[str, str], monkeypatch: pytest.MonkeyPatch) -> str:
    r = confirmar_reserva(client, flujo)
    monkeypatch.setattr(prestamos, "ahora", lambda: LUNES + timedelta(minutes=1))
    prestamo = client.post(
        "/loans",
        headers=auth(flujo),
        json={
            "origin_reservation_id": r["id"],
            "due_at": r["ends_at"],
            "use_mode": "RETIRO",
            "delivered_condition": "Bueno",
        },
    )
    assert prestamo.status_code == 201, prestamo.text
    return prestamo.json()["id"]


def test_usuarios_busqueda_edicion_rol_y_proteccion(
    client: TestClient, flujo_basico: dict[str, str]
) -> None:
    flujo = flujo_basico
    admin = auth(flujo)
    estudiante = flujo["persona"]
    filas = client.get("/people?search=20260001&role=ESTUDIANTE", headers=admin).json()
    assert [p["id"] for p in filas] == [estudiante]
    id_admin = client.get("/me", headers=admin).json()["id"]
    assert client.post(f"/people/{id_admin}/deactivate", headers=admin).status_code == 409
    assert client.delete(f"/people/{id_admin}", headers=admin).status_code == 409

    editada = client.patch(
        f"/people/{estudiante}",
        headers=admin,
        json={
            "first_names": "Luis",
            "last_names": "Editado",
            "institutional_email": "otro@example.test",
        },
    )
    assert editada.status_code == 200, editada.text
    creada = client.post(
        "/reservations", headers=auth(flujo, "estudiante"), json=datos_reserva(flujo)
    )
    assert creada.status_code == 201, creada.text
    confirmada = client.post(
        f"/reservations/{creada.json()['id']}/decision", headers=admin, json={"confirm": True}
    )
    assert confirmada.status_code == 200, confirmada.text
    cambio = client.patch(
        f"/people/{estudiante}/role",
        headers=admin,
        json={"role": "PERSONAL_ADMINISTRATIVO", "reason": "Cambio de actividad"},
    )
    assert cambio.status_code == 200, cambio.text
    assert cambio.json()["applicant_id"] == flujo["solicitante"]
    assert client.get("/me", headers=auth(flujo, "estudiante")).status_code == 401
    assert client.get("/reservations", headers=admin).json()[0]["state"] == "CANCELADA"
    impedimento = client.delete(f"/people/{estudiante}", headers=admin)
    assert impedimento.status_code == 409
    assert "historial de reservas" in impedimento.json()["detail"]


def test_ciclo_de_cuenta_y_correo_calculado(
    client: TestClient, flujo_basico: dict[str, str], session_factory: sessionmaker[Session]
) -> None:
    admin = auth(flujo_basico)
    alumno = auth(flujo_basico, "estudiante")
    credenciales = {"username": "maria-garcia", "password": "clave-personal-prueba"}
    datos = {
        "document_type": "DNI",
        "document_number": "11223347",
        "first_names": "María Elena",
        "first_surname": "García",
        "second_surname": "López",
        "role": "PERSONAL_ADMINISTRATIVO",
        "school_affiliation": "EPCC",
        "start_date": "2026-01-01",
        **credenciales,
    }
    incompleta = client.post(
        "/people", headers=admin, json={k: v for k, v in datos.items() if k != "second_surname"}
    )
    assert incompleta.status_code == 422
    creada = client.post("/people", headers=admin, json=datos)
    assert creada.status_code == 201, creada.text
    assert creada.json()["institutional_email"] == "mgarcial@unsa.edu.pe"
    duplicada = client.post(
        "/people",
        headers=admin,
        json={**datos, "first_names": "Marta", "document_number": "11223349", "username": "marta"},
    )
    assert duplicada.status_code == 409
    assert "correo institucional calculado ya existe" in duplicada.json()["detail"]
    id_persona = creada.json()["id"]
    ruta = f"/people/{id_persona}"
    cambio = client.patch(
        f"{ruta}/role",
        headers=admin,
        json={"role": "ESTUDIANTE", "cui": "20261249", "semester": 6, "reason": "Nuevo perfil"},
    )
    assert cambio.status_code == 200, cambio.text
    assert cambio.json()["institutional_email"] == "mgarcial@unsa.edu.pe"
    with session_factory() as sesion:
        perfil = sesion.get(PerfilEstudiante, int(creada.json()["applicant_id"]))
        assert perfil is not None and perfil.programa == "Ciencia de la Computación"
    viejo = client.post("/auth/token", data=credenciales).json()["access_token"]
    assert client.post(f"{ruta}/activate", headers=alumno).status_code == 403
    assert client.delete(ruta, headers=alumno).status_code == 403
    baja = client.post(f"{ruta}/deactivate", headers=admin)
    assert baja.json()["state"] == "INACTIVA" and baja.json()["account_active"] is False
    assert client.post("/auth/token", data=credenciales).status_code == 401
    alta = client.post(f"{ruta}/activate", headers=admin)
    assert alta.json()["state"] == "ACTIVA" and alta.json()["account_active"] is True
    assert client.get("/me", headers={"Authorization": f"Bearer {viejo}"}).status_code == 401
    nuevo = client.post("/auth/token", data=credenciales).json()["access_token"]
    assert client.get("/me", headers={"Authorization": f"Bearer {nuevo}"}).status_code == 200
    assert client.delete(ruta, headers=admin).status_code == 204
    assert client.get("/me", headers={"Authorization": f"Bearer {nuevo}"}).status_code == 401
    assert client.get(ruta, headers=admin).status_code == 404
    with session_factory() as sesion:
        acciones = set(
            sesion.scalars(
                select(EventoAuditoria.accion).where(
                    EventoAuditoria.entidad_id == id_persona,
                    EventoAuditoria.tipo_entidad == "Persona",
                )
            )
        )
        assert {"PERSONA_DESACTIVADA", "PERSONA_ACTIVADA", "PERSONA_ELIMINADA"} <= acciones


def test_editar_tipo_conserva_relaciones_y_aplica_prestabilidad(
    client: TestClient, flujo_basico: dict[str, str]
) -> None:
    flujo = flujo_basico
    admin, alumno = auth(flujo), auth(flujo, "estudiante")
    ruta = f"/inventory/types/{flujo['tipo']}"
    datos = {"name": "Informática", "lendable": False}
    assert client.patch(ruta, headers=alumno, json=datos).status_code == 403
    tipo = client.patch(ruta, headers=admin, json=datos)
    assert tipo.status_code == 200, tipo.text
    assert tipo.json() == {"id": flujo["tipo"], "active": True, **datos}
    categorias = client.get("/inventory/categories", headers=admin).json()
    assert any(
        c["id"] == flujo["categoria"] and c["item_type_id"] == flujo["tipo"] for c in categorias
    )
    assert (
        client.post("/reservations", headers=alumno, json=datos_reserva(flujo)).status_code == 409
    )
    assert (
        client.patch(ruta, headers=admin, json={"lendable": True}).json()["name"] == "Informática"
    )
    assert (
        client.post("/reservations", headers=alumno, json=datos_reserva(flujo)).status_code == 201
    )


def test_historial_sanciones_por_persona(
    client: TestClient, flujo_basico: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    flujo = flujo_basico
    admin, alumno = auth(flujo), auth(flujo, "estudiante")
    prestamos_ids = [entregar(client, flujo, monkeypatch)]
    unidad = registrar_otra_unidad(client, flujo)
    prestamos_ids.append(entregar(client, {**flujo, "unidad": unidad}, monkeypatch))
    for prestamo_id in prestamos_ids:
        respuesta = client.post(
            "/sanctions",
            headers=admin,
            json={
                "prestamo_id": prestamo_id,
                "tipo": "ADVERTENCIA",
                "motivo": "Demora de prueba",
            },
        )
        assert respuesta.status_code == 201, respuesta.text
    titular = {"person_id": flujo["persona"]}
    para_admin = client.get("/sanctions", headers=admin, params=titular)
    para_alumno = client.get("/sanctions", headers=alumno, params=titular)
    assert [s["prestamo_id"] for s in para_admin.json()] == prestamos_ids[::-1]
    assert [s["id"] for s in para_admin.json()] == [s["id"] for s in para_alumno.json()]
    otro = {"person_id": client.get("/me", headers=admin).json()["id"]}
    assert client.get("/sanctions", headers=alumno, params=otro).status_code == 403
    assert client.get("/sanctions", headers=admin, params=otro).json() == []
    assert client.delete(f"/people/{flujo['persona']}", headers=admin).status_code == 409


def test_inventario_alta_unificada_estado_disponibilidad_y_rollback(
    client: TestClient, flujo_basico: dict[str, str]
) -> None:
    flujo = flujo_basico
    admin = auth(flujo)
    alumno = auth(flujo, "estudiante")
    unidad = registrar_otra_unidad(client, flujo)
    filtros = {
        "starts_at": LUNES.isoformat(),
        "ends_at": (LUNES + timedelta(hours=1)).isoformat(),
        "search": "Proyector",
    }
    respuesta = client.get("/inventory/availability", headers=alumno, params=filtros)
    assert respuesta.status_code == 200, respuesta.text
    assert [u["id"] for u in respuesta.json()] == [unidad]
    publico = client.get("/inventory/units?search=Proyector", headers=alumno).json()[0]
    interno = client.get("/inventory/units?search=Proyector", headers=admin).json()[0]
    assert "serial_number" not in publico and "custody" not in publico
    assert fullmatch(r"[0-9]{16}", interno["serial_number"])
    assert interno["custody"] == "Sin asignar"
    assert interno["condition"] == "Sin verificar"
    assert publico["item_type_id"] == flujo["tipo"]
    r = client.post("/reservations", headers=alumno, json=datos_reserva(flujo, unidad))
    assert r.status_code == 201, r.text
    assert r.json()["unit_code"] == "EPCC-PR-02"
    listado = client.get("/reservations", headers=alumno).json()
    assert listado[0]["unit_name"] == "Proyector de prueba"
    estado = f"/inventory/units/{unidad}/state"
    assert (
        client.patch(
            estado, headers=alumno, json={"state": "BAJA", "reason": "Revisión"}
        ).status_code
        == 403
    )
    assert (
        client.patch(
            estado, headers=admin, json={"state": "MANTENIMIENTO", "reason": "Revisión"}
        ).status_code
        == 200
    )
    assert client.get("/inventory/availability", headers=alumno, params=filtros).json() == []
    assert (
        client.post("/reservations", headers=alumno, json=datos_reserva(flujo, unidad)).status_code
        == 409
    )
    assert (
        client.patch(
            estado, headers=admin, json={"state": "DISPONIBLE", "reason": "Reparación concluida"}
        ).status_code
        == 200
    )
    cantidad = len(client.get("/inventory/items", headers=admin).json())
    duplicada = client.post(
        "/inventory/register",
        headers=admin,
        json={
            "item": {"category_id": flujo["categoria"], "name": "Ficha que se debe revertir"},
            "unit": {
                "inventory_code": "EPCC-PR-02",
                "serial_number": "S2",
                "location": "Laboratorio",
                "custody": "EPCC",
                "condition": "Bueno",
            },
        },
    )
    assert duplicada.status_code == 409
    assert "código de inventario ya está registrado" in duplicada.json()["detail"]
    assert len(client.get("/inventory/items", headers=admin).json()) == cantidad
    ficha = client.post(
        "/inventory/items",
        headers=admin,
        json={"category_id": flujo["categoria"], "name": "Ficha anterior sin unidad"},
    )
    assert ficha.status_code == 201, ficha.text
    pendientes = client.get("/inventory/items?without_unit=true", headers=admin).json()
    assert [f["id"] for f in pendientes] == [ficha.json()["id"]]
    completada = client.post(
        "/inventory/units",
        headers=admin,
        json={
            "item_card_id": ficha.json()["id"],
            "inventory_code": "EPCC-EX-01",
            "location": "Laboratorio",
        },
    )
    assert completada.status_code == 201, completada.text
    assert client.get("/inventory/items?without_unit=true", headers=admin).json() == []


def test_serie_duplicada_rechaza_el_alta_sin_dejar_ficha(
    client: TestClient,
    flujo_basico: dict[str, str],
) -> None:
    cabeceras = auth(flujo_basico)
    datos = {
        "item": {"category_id": flujo_basico["categoria"], "name": "Adaptador de prueba"},
        "unit": {
            "inventory_code": "ADAPTADOR-01",
            "location": "Laboratorio",
            "serial_number": " serie-001 ",
        },
    }
    respuesta = client.post("/inventory/register", headers=cabeceras, json=datos)
    assert respuesta.status_code == 409
    assert "número de serie ya está registrado" in respuesta.json()["detail"]
    assert client.get("/inventory/items?without_unit=true", headers=cabeceras).json() == []

    for codigo, serie in [("ADAPTADOR-01", "Sin serie"), ("ADAPTADOR-02", " ")]:
        datos["unit"].update(inventory_code=codigo, serial_number=serie)
        alta = client.post("/inventory/register", headers=cabeceras, json=datos)
        assert alta.status_code == 201, alta.text
        assert fullmatch(r"[0-9]{16}", alta.json()["serial_number"])
    unidades = client.get("/inventory/units", headers=cabeceras).json()
    assert len(unidades) == len({fila["serial_number"] for fila in unidades}) == 3


def test_arranque_completa_series_historicas_y_protege_la_tabla(
    client: TestClient,
    flujo_basico: dict[str, str],
    session_factory: sessionmaker[Session],
) -> None:
    unidad_id = int(registrar_otra_unidad(client, flujo_basico))
    motor = session_factory.kw["bind"]
    with motor.begin() as conexion:
        conexion.execute(DropIndex(INDICE_SERIE_UNICA))
        conexion.execute(
            update(UnidadFisica)
            .where(UnidadFisica.id == unidad_id)
            .values(numero_serie="Sin serie")
        )

    inicializar_base_datos(motor)
    consulta = select(UnidadFisica.numero_serie).where(UnidadFisica.id == unidad_id)
    with motor.connect() as conexion:
        serie = conexion.scalar(consulta)
        assert serie is not None and fullmatch(r"[0-9]{16}", serie)
    inicializar_base_datos(motor)
    with motor.connect() as conexion:
        assert conexion.scalar(consulta) == serie
    with pytest.raises(IntegrityError), motor.begin() as conexion:
        conexion.execute(
            update(UnidadFisica)
            .where(UnidadFisica.id == unidad_id)
            .values(numero_serie="serie-001")
        )


def test_modulos_retirados_no_se_publican_ni_responden(
    client: TestClient, flujo_basico: dict[str, str]
) -> None:
    rutas = client.get("/openapi.json").json()["paths"]
    assert not any(ruta.startswith(("/academic", "/policies")) for ruta in rutas)
    admin = auth(flujo_basico)
    for ruta in (
        "/academic/students",
        "/academic/terms",
        "/academic/records",
        "/academic/enrollments",
        "/policies",
        "/policies/applicable",
        "/policies/1/history",
    ):
        assert client.get(ruta, headers=admin).status_code == 404
    for ruta in ("/academic/terms", "/academic/records", "/academic/enrollments", "/policies"):
        assert client.post(ruta, headers=admin, json={}).status_code == 404
    assert client.get("/academic.js").status_code == 404
    assert client.get("/politicas.js").status_code == 404


def test_sanciones_permisos_apelacion_bloqueo_devolucion_y_seguimiento(
    client: TestClient, flujo_basico: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    flujo = flujo_basico
    admin = auth(flujo)
    alumno = auth(flujo, "estudiante")
    unidad = registrar_otra_unidad(client, flujo)
    prestamo = entregar(client, flujo, monkeypatch)
    nueva = datos_reserva(flujo, unidad)
    pendiente = client.post("/reservations", headers=alumno, json=nueva)
    assert pendiente.status_code == 201, pendiente.text
    decision = f"/reservations/{pendiente.json()['id']}/decision"
    datos = {
        "prestamo_id": prestamo,
        "tipo": "BLOQUEO_RESERVAS",
        "motivo": "Prueba de incumplimiento",
    }
    assert client.post("/sanctions", headers=alumno, json=datos).status_code == 403
    sancion = client.post("/sanctions", headers=admin, json=datos)
    assert sancion.status_code == 201, sancion.text
    assert client.post("/sanctions", headers=admin, json=datos).status_code == 409
    ident = sancion.json()["id"]
    lista = client.get("/sanctions", headers=alumno)
    assert lista.status_code == 200, lista.text
    assert lista.json()[0]["estado"] == "ACTIVA"
    advertencia = client.post("/sanctions", headers=admin, json={**datos, "tipo": "ADVERTENCIA"})
    assert advertencia.status_code == 201, advertencia.text
    for offset, esperado in enumerate([advertencia.json()["id"], ident]):
        pagina = client.get("/sanctions", headers=alumno, params={"limit": 1, "offset": offset})
        assert pagina.status_code == 200, pagina.text
        assert [fila["id"] for fila in pagina.json()] == [esperado]
    assert client.post("/reservations", headers=alumno, json=nueva).status_code == 403
    confirmar = client.post(decision, headers=admin, json={"confirm": True})
    assert confirmar.status_code == 409 and "bloqueo" in confirmar.json()["detail"]
    assert (
        client.post(
            f"/sanctions/{ident}/appeal",
            headers=alumno,
            json={
                "motivo": "Solicito revisión de la evidencia",
            },
        ).status_code
        == 204
    )
    apeladas = client.get("/sanctions", headers=alumno).json()
    assert next(fila for fila in apeladas if fila["id"] == ident)["estado"] == "APELADA"
    assert client.post("/reservations", headers=alumno, json=nueva).status_code == 201
    assert client.post(decision, headers=admin, json={"confirm": True}).status_code == 200
    assert (
        client.post(
            f"/sanctions/{ident}/decision",
            headers=admin,
            json={
                "accion": "ratificar",
                "motivo": "Revisión concluida",
            },
        ).status_code
        == 204
    )
    assert client.post("/reservations", headers=alumno, json=nueva).status_code == 403
    monkeypatch.setattr(consultas_prestamos, "ahora", lambda: LUNES + timedelta(hours=4))
    vista = client.get(
        "/loans/overview",
        headers=alumno,
        params={"filter_by": "VENCIDO", "limit": 1, "page": 2},
    )
    assert vista.status_code == 200, vista.text
    assert vista.json() == {"loans": [], "total": 1, "open_count": 1, "overdue_count": 1}
    devolucion = f"/loans/{prestamo}/return"
    assert client.post(devolucion, headers=admin, json={"condition": "a" * 101}).status_code == 422
    assert client.post(devolucion, headers=admin, json={"condition": "a" * 100}).status_code == 200
    assert client.post(devolucion, headers=admin, json={"condition": "Bueno"}).status_code == 409
    assert (
        client.post(
            f"/sanctions/{ident}/decision",
            headers=admin,
            json={
                "accion": "cumplir",
                "motivo": "Cumplimiento acreditado",
            },
        ).status_code
        == 204
    )
    fila = next(
        fila for fila in client.get("/sanctions", headers=alumno).json() if fila["id"] == ident
    )
    assert fila["estado"] == "CUMPLIDA"
    assert fila["cumplimiento"] == "Cumplimiento acreditado"
    assert (
        client.get(
            "/reports/tracking", headers=alumno, params={"unit_id": flujo["unidad"]}
        ).status_code
        == 403
    )
    informe = client.get(
        "/reports/tracking",
        headers=admin,
        params={
            "person_id": flujo["persona"],
            "unit_id": flujo["unidad"],
            "limit": 1,
        },
    )
    assert informe.status_code == 200, informe.text
    assert informe.json()["total_prestamos"] == 1
    assert informe.json()["prestamos"][0]["estado"] == "DEVUELTO"
    assert informe.json()["reservas"][0]["estado"] == "ATENDIDA"


def test_advertencia_no_bloquea_y_solo_el_titular_puede_apelar(
    client: TestClient, flujo_basico: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    flujo = flujo_basico
    alumno = auth(flujo, "estudiante")
    admin = auth(flujo)
    unidad = registrar_otra_unidad(client, flujo)
    prestamo = entregar(client, flujo, monkeypatch)
    advertencia = client.post(
        "/sanctions",
        headers=admin,
        json={
            "prestamo_id": prestamo,
            "tipo": "ADVERTENCIA",
            "motivo": "Recordatorio de condiciones",
        },
    )
    assert advertencia.status_code == 201, advertencia.text
    assert (
        client.post("/reservations", headers=alumno, json=datos_reserva(flujo, unidad)).status_code
        == 201
    )
    enlace = f"/sanctions/{advertencia.json()['id']}/appeal"
    assert client.post(enlace, headers=admin, json={"motivo": "Revisión"}).status_code == 404
    assert client.post(enlace, headers=alumno, json={"motivo": "Revisión"}).status_code == 204
    assert client.post(enlace, headers=alumno, json={"motivo": "Repetida"}).status_code == 409
    assert client.get("/sanctions", headers=alumno).json()[0]["estado"] == "APELADA"


@pytest.mark.parametrize("codigo", [None, "ALT-001"])
def test_registro_estudiantil_con_cui_y_codigo_alternativo_opcional(
    client: TestClient,
    flujo_basico: dict[str, str],
    session_factory: sessionmaker[Session],
    codigo: str | None,
) -> None:
    alta = client.post(
        "/people",
        headers=auth(flujo_basico),
        json={
            "cui": " 20268888 ",
            "student_code": codigo,
            "document_type": "DNI",
            "document_number": "77889900",
            "first_names": "Estudiante",
            "first_surname": "De la Prueba",
            "second_surname": "López",
            "role": "ESTUDIANTE",
            "semester": 8,
            "school_affiliation": "EPCC",
            "start_date": "2026-01-01",
            "username": "registro",
            "password": "clave-estudiantil-prueba",
        },
    )
    assert alta.status_code == 201, alta.text
    assert alta.json()["cui"] == "20268888"
    assert alta.json()["institutional_email"] == "edelapruebal@unsa.edu.pe"
    with session_factory() as sesion:
        perfil = sesion.get(PerfilEstudiante, int(alta.json()["applicant_id"]))
        assert perfil is not None and perfil.codigo_universitario == (codigo or "20268888")
        assert perfil.programa == "Ciencia de la Computación"


def test_baja_resuelve_la_reserva_en_curso_sin_entrega(
    client: TestClient, flujo_basico: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    admin = auth(flujo_basico)
    alumno = auth(flujo_basico, "estudiante")
    solicitud = client.post("/reservations", headers=alumno, json=datos_reserva(flujo_basico))
    assert solicitud.status_code == 201, solicitud.text
    ident = solicitud.json()["id"]
    assert (
        client.post(
            f"/reservations/{ident}/decision", headers=admin, json={"confirm": True}
        ).status_code
        == 200
    )
    monkeypatch.setattr(usuarios, "ahora", lambda: LUNES + timedelta(minutes=1))
    baja = client.post(f"/people/{flujo_basico['persona']}/deactivate", headers=admin)
    assert baja.status_code == 200, baja.text
    fila = client.get("/reservations", headers=admin).json()[0]
    assert fila["state"] == "CANCELADA" and fila["decision_reason"] == "Cuenta desactivada"
    estado = client.patch(
        f"/inventory/units/{flujo_basico['unidad']}/state",
        headers=admin,
        json={"state": "MANTENIMIENTO", "reason": "Revisión técnica"},
    )
    assert estado.status_code == 200, estado.text


def test_reserva_vencida_sin_revision_puede_rechazarse(
    client: TestClient, flujo_basico: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    flujo = flujo_basico
    creada = client.post(
        "/reservations", headers=auth(flujo, "estudiante"), json=datos_reserva(flujo)
    )
    assert creada.status_code == 201, creada.text
    ruta = f"/reservations/{creada.json()['id']}/decision"

    monkeypatch.setattr(reservas, "ahora", lambda: LUNES)
    monkeypatch.setattr(reportes, "ahora", lambda: LUNES)
    admin = auth(flujo)
    confirmada = client.post(ruta, headers=admin, json={"confirm": True})
    assert confirmada.status_code == 409
    resumen = client.get("/reports/summary", headers=admin).json()
    assert resumen["reservas_por_estado"] == {"PENDIENTE": 1}
    assert resumen["reservas_por_fase"] == {"SIN_REVISION": 1}

    rechazada = client.post(
        ruta, headers=admin, json={"confirm": False, "reason": "Turno sin revisión oportuna"}
    )
    assert rechazada.status_code == 200, rechazada.text
    assert rechazada.json()["state"] == "RECHAZADA"
    assert rechazada.json()["decision_reason"] == "Turno sin revisión oportuna"


def test_reportes_distingue_reserva_sin_entrega(
    client: TestClient, flujo_basico: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    flujo = flujo_basico
    admin = auth(flujo)
    r = client.post("/reservations", headers=auth(flujo, "estudiante"), json=datos_reserva(flujo))
    assert r.status_code == 201, r.text
    assert (
        client.post(
            f"/reservations/{r.json()['id']}/decision", headers=admin, json={"confirm": True}
        ).status_code
        == 200
    )
    monkeypatch.setattr(reportes, "ahora", lambda: LUNES + timedelta(hours=3))
    resumen = client.get("/reports/summary", headers=admin).json()
    assert resumen["reservas_por_fase"] == {"SIN_ENTREGA": 1}
    assert resumen["reservas_por_estado"] == {"CONFIRMADA": 1}


def test_bandeja_filtra_y_prioriza_antes_del_limite(
    client: TestClient,
    flujo_basico: dict[str, str],
    session_factory: sessionmaker[Session],
) -> None:
    instante = datetime.now(UTC)
    with session_factory.begin() as sesion:
        vigente, proxima, posterior = [
            Reserva(
                solicitante_id=int(flujo_basico["solicitante"]),
                unidad_id=int(flujo_basico["unidad"]),
                inicio=instante + timedelta(hours=horas),
                fin=instante + timedelta(hours=horas + 2),
                uso_previsto="Probar la cola de trabajo",
                estado=estado,
            )
            for horas, estado in [
                (-1, EstadoReserva.CONFIRMADA),
                (1, EstadoReserva.PENDIENTE),
                (3, EstadoReserva.PENDIENTE),
            ]
        ]
        sesion.add_all([vigente, proxima, posterior])

    admin = {"Authorization": flujo_basico["admin"]}
    for parametros, reserva in [
        ({"limit": 1}, posterior),
        ({"limit": 1, "prioritize": "true"}, proxima),
        ({"limit": 1, "prioritize": "true", "offset": 1}, posterior),
        ({"limit": 1, "prioritize": "true", "offset": 2}, vigente),
        ({"limit": 1, "phase": "EN_CURSO"}, vigente),
    ]:
        respuesta = client.get("/reservations", params=parametros, headers=admin)
        assert respuesta.status_code == 200, respuesta.text
        assert [fila["id"] for fila in respuesta.json()] == [str(reserva.id)]
    assert client.get("/reservations", params={"offset": -1}, headers=admin).status_code == 422


@pytest.mark.skipif(not getenv("EPCC_TEST_POSTGRES_URL"), reason="Requiere PostgreSQL")
def test_confirmaciones_concurrentes(client: TestClient, flujo_basico: dict[str, str]) -> None:
    alumno = auth(flujo_basico, "estudiante")
    admin = auth(flujo_basico)
    otra_persona = client.post(
        "/people",
        headers=admin,
        json={
            "document_type": "DNI",
            "document_number": "11223345",
            "first_names": "Silvia",
            "first_surname": "Docente",
            "second_surname": "Prueba",
            "role": "DOCENTE",
            "school_affiliation": "EPCC",
            "start_date": LUNES.date().isoformat(),
            "username": "docente",
            "password": "clave-docente-de-prueba",
            "teacher_code": "DOC-02",
            "specialty": "Computación",
        },
    )
    assert otra_persona.status_code == 201, otra_persona.text
    iniciar_sesion = client.post(
        "/auth/token", data={"username": "docente", "password": "clave-docente-de-prueba"}
    )
    assert iniciar_sesion.status_code == 200, iniciar_sesion.text
    docente = {"Authorization": "Bearer " + iniciar_sesion.json()["access_token"]}
    inicio = Barrier(2, timeout=10)

    def solicitar(encabezado: dict[str, str]) -> str:
        inicio.wait()
        r = client.post("/reservations", headers=encabezado, json=datos_reserva(flujo_basico))
        assert r.status_code == 201, r.text
        return r.json()["id"]

    def confirmar(ident: str) -> int:
        inicio.wait()
        return client.post(
            f"/reservations/{ident}/decision", headers=admin, json={"confirm": True}
        ).status_code

    with ThreadPoolExecutor(max_workers=2) as ejecutor:
        ids = list(ejecutor.map(solicitar, [alumno, docente]))
        assert sorted(ejecutor.map(confirmar, ids)) == [200, 409]
    assert sorted(r["state"] for r in client.get("/reservations", headers=admin).json()) == [
        "CONFIRMADA",
        "PENDIENTE",
    ]
    intervalo = datos_reserva(flujo_basico)
    filtros = {
        "starts_at": intervalo["starts_at"],
        "ends_at": intervalo["ends_at"],
        "search": "EPCC-001",
    }
    assert client.get("/inventory/availability", headers=docente, params=filtros).json() == []
    conflicto = client.post("/reservations", headers=docente, json=intervalo)
    assert conflicto.status_code == 409 and "cruza" in conflicto.json()["detail"]

    filtros["starts_at"] = intervalo["ends_at"]
    filtros["ends_at"] = (LUNES + timedelta(hours=4)).isoformat()
    libre = client.get("/inventory/availability", headers=docente, params=filtros)
    assert [unidad["id"] for unidad in libre.json()] == [flujo_basico["unidad"]]


@pytest.mark.skipif(not getenv("EPCC_TEST_POSTGRES_URL"), reason="Requiere PostgreSQL")
def test_entrega_y_devolucion_concurrentes(
    client: TestClient, flujo_basico: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    reserva = confirmar_reserva(client, flujo_basico)
    admin = auth(flujo_basico)
    monkeypatch.setattr(prestamos, "ahora", lambda: LUNES + timedelta(minutes=1))
    entrega = {
        "origin_reservation_id": reserva["id"],
        "due_at": reserva["ends_at"],
        "use_mode": "RETIRO",
        "delivered_condition": "Bueno",
    }

    with ThreadPoolExecutor(max_workers=2) as ejecutor:
        entregas = [
            ejecutor.submit(client.post, "/loans", headers=admin, json=entrega) for _ in range(2)
        ]
    assert sorted(tarea.result().status_code for tarea in entregas) == [201, 409]

    prestamos_creados = client.get("/loans", headers=admin).json()
    assert len(prestamos_creados) == 1
    assert client.get("/reservations", headers=admin).json()[0]["state"] == "ATENDIDA"
    assert client.get("/inventory/units", headers=admin).json()[0]["state"] == "PRESTADA"

    monkeypatch.setattr(prestamos, "ahora", lambda: LUNES + timedelta(minutes=2))
    devolucion = f"/loans/{prestamos_creados[0]['id']}/return"
    with ThreadPoolExecutor(max_workers=2) as ejecutor:
        devoluciones = [
            ejecutor.submit(client.post, devolucion, headers=admin, json={"condition": "Bueno"})
            for _ in range(2)
        ]
    assert sorted(tarea.result().status_code for tarea in devoluciones) == [200, 409]

    assert client.get("/loans", headers=admin).json()[0]["state"] == "DEVUELTO"
    assert client.get("/inventory/units", headers=admin).json()[0]["state"] == "DISPONIBLE"
