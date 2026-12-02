"""Reglas de reserva y recorridos completos de préstamos con datos históricos."""

from datetime import UTC, datetime, timedelta
from json import dumps, loads

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session, sessionmaker

from app.application import catalogo, consultas_prestamos, prestamos, reservas
from app.infrastructure.base_datos import inicializar_base_datos
from app.infrastructure.modelos import (
    Categoria,
    EstadoUnidad,
    EventoAuditoria,
    PoliticaPrestamo,
    Rol,
    TipoBien,
    UnidadFisica,
    UnidadTiempo,
)
from app.infrastructure.modelos_sql import (
    DevolucionDelPrestamo,
    EntregaDelPrestamo,
    PrestamoAprobadoDeReserva,
    RegistroBienesFisicosPrestamo,
    ReglasDelPrestamo,
    VersionDeLaPolitica,
)

pytestmark = pytest.mark.usefixtures("sin_horario_laboral")


def encabezado(flujo: dict[str, str], rol: str = "admin") -> dict[str, str]:
    return {"Authorization": flujo[rol]}


def cargar_version_preexistente(
    session_factory: sessionmaker[Session],
    flujo: dict[str, str],
    desde: datetime,
    *,
    permitido: bool = True,
    dias: int = 2,
) -> None:
    """Reproduce el resultado de una publicación hecha con la versión anterior de la app."""
    tipo_id = int(flujo["tipo"])
    with session_factory.begin() as sesion:
        anterior = sesion.scalar(
            select(PoliticaPrestamo).where(
                PoliticaPrestamo.tipo_bien_id == tipo_id, PoliticaPrestamo.rol == Rol.ESTUDIANTE
            )
        )
        assert anterior is not None
        anterior.vigente_hasta = desde
        nueva = PoliticaPrestamo(
            nombre="Restricción preexistente",
            tipo_bien_id=tipo_id,
            rol=Rol.ESTUDIANTE,
            version=2,
            maximo_unidades=1,
            duracion_maxima=dias,
            unidad_duracion=UnidadTiempo.DIAS,
            vigente_desde=desde,
        )
        sesion.add(nueva)
        regla = sesion.scalar(
            select(ReglasDelPrestamo).where(
                ReglasDelPrestamo.id_tipo_bien == tipo_id,
                ReglasDelPrestamo.tipo_solicitante == "ESTUDIANTE",
            )
        )
        assert regla is not None
        regla.permitido = permitido
        regla.cantidad_maxima_bienes = regla.cantidad_maxima_prestamos = 1
        sesion.flush()
        sesion.add(
            VersionDeLaPolitica(id_politica=nueva.id, contenido=dumps({"permitted": permitido}))
        )


def unidad_adicional(client: TestClient, flujo: dict[str, str], numero: int) -> str:
    ficha = client.post(
        "/inventory/items",
        headers=encabezado(flujo),
        json={
            "name": f"Laptop {numero}",
            "category_id": flujo["categoria"],
        },
    )
    assert ficha.status_code == 201, ficha.text
    unidad = client.post(
        "/inventory/units",
        headers=encabezado(flujo),
        json={
            "item_card_id": ficha.json()["id"],
            "inventory_code": f"EPCC-{numero}",
            "serial_number": f"SERIE-{numero}",
            "location": "EPCC",
            "custody": "EPCC",
            "condition": "Bueno",
        },
    )
    assert unidad.status_code == 201, unidad.text
    return unidad.json()["id"]


def reservar(
    client: TestClient,
    flujo: dict[str, str],
    inicio: datetime,
    duracion: timedelta = timedelta(days=2),
    unidad: str | None = None,
    solicitante: str = "estudiante",
):
    return client.post(
        "/reservations",
        headers=encabezado(flujo, solicitante),
        json={
            "unit_id": unidad or flujo["unidad"],
            "starts_at": inicio.isoformat(),
            "ends_at": (inicio + duracion).isoformat(),
            "intended_use": "Prueba de políticas",
        },
    )


def confirmar(client: TestClient, flujo: dict[str, str], identificador: str):
    return client.post(
        f"/reservations/{identificador}/decision", headers=encabezado(flujo), json={"confirm": True}
    )


def mover_reloj(monkeypatch: pytest.MonkeyPatch, fecha: datetime) -> None:
    for modulo in (catalogo, reservas, prestamos, consultas_prestamos):
        monkeypatch.setattr(modulo, "ahora", lambda: fecha)


def crear_docente(
    client: TestClient, flujo: dict[str, str], *, administrador: bool = False
) -> None:
    respuesta = client.post(
        "/people",
        headers=encabezado(flujo),
        json={
            "document_type": "DNI",
            "document_number": "22222222",
            "first_names": "Docente",
            "last_names": "De prueba",
            "institutional_email": "docente@example.test",
            "role": "DOCENTE",
            "school_affiliation": "EPCC",
            "start_date": "2026-01-01",
            "username": "docente",
            "password": "clave-docente-de-prueba",
            "teacher_code": "DOC-01",
            "specialty": "Computación",
            "is_admin": administrador,
        },
    )
    assert respuesta.status_code == 201, respuesta.text
    iniciar_sesion = client.post(
        "/auth/token", data={"username": "docente", "password": "clave-docente-de-prueba"}
    )
    assert iniciar_sesion.status_code == 200, iniciar_sesion.text
    flujo["docente"] = "Bearer " + iniciar_sesion.json()["access_token"]


def test_limites_iniciales_en_disponibilidad_y_arranque_idempotente(
    client: TestClient,
    flujo_basico: dict[str, str],
    session_factory: sessionmaker[Session],
) -> None:
    crear_docente(client, flujo_basico)
    inicio = datetime.now(UTC) + timedelta(days=1)
    for _ in range(2):
        for rol, dias in (("estudiante", 3), ("docente", 7)):
            respuesta = client.get(
                "/inventory/availability",
                headers=encabezado(flujo_basico, rol),
                params={
                    "item_card_id": flujo_basico["ficha"],
                    "starts_at": inicio.isoformat(),
                    "ends_at": (inicio + timedelta(hours=2)).isoformat(),
                },
            )
            assert respuesta.status_code == 200, respuesta.text
            (unidad,) = respuesta.json()
            assert unidad["reservation_limits"] == {"max_units": 2, "max_days": dias}
            assert "serial_number" not in unidad
        inicializar_base_datos(session_factory.kw["bind"])
    with session_factory() as sesion:
        cantidad = sesion.scalar(
            select(func.count()).where(PoliticaPrestamo.tipo_bien_id == int(flujo_basico["tipo"]))
        )
        assert cantidad == 2


@pytest.mark.parametrize("cantidad,permitido", [(1, True), (0, False)])
def test_reglas_manuales_previas_se_conservan_al_crear_la_primera_version(
    session_factory: sessionmaker[Session],
    cantidad: int,
    permitido: bool,
) -> None:
    with session_factory.begin() as sesion:
        tipo = TipoBien(nombre="Tipo con regla manual")
        sesion.add(tipo)
        sesion.flush()
        identificador = tipo.id
        sesion.add(
            ReglasDelPrestamo(
                id_tipo_bien=identificador,
                tipo_solicitante="ESTUDIANTE",
                cantidad_maxima_prestamos=cantidad,
                cantidad_maxima_bienes=cantidad,
                permitido=True,
            )
        )
    inicializar_base_datos(session_factory.kw["bind"])
    with session_factory() as sesion:
        regla = sesion.scalar(
            select(ReglasDelPrestamo).where(
                ReglasDelPrestamo.id_tipo_bien == identificador,
                ReglasDelPrestamo.tipo_solicitante == "ESTUDIANTE",
            )
        )
        assert regla is not None and regla.cantidad_maxima_bienes == cantidad
        politica = sesion.scalar(
            select(PoliticaPrestamo).where(
                PoliticaPrestamo.tipo_bien_id == identificador,
                PoliticaPrestamo.rol == Rol.ESTUDIANTE,
            )
        )
        assert politica is not None and politica.maximo_unidades == 1
        version = sesion.scalar(
            select(VersionDeLaPolitica).where(VersionDeLaPolitica.id_politica == politica.id)
        )
        assert version is not None
        assert loads(version.contenido)["permitted"] is permitido


@pytest.mark.parametrize(("permitido", "estado"), [(True, 200), (False, 403)])
def test_version_programada_en_busqueda_solicitud_y_confirmacion(
    client: TestClient,
    flujo_basico: dict[str, str],
    session_factory: sessionmaker[Session],
    permitido: bool,
    estado: int,
) -> None:
    futuro = datetime.now(UTC) + timedelta(days=2)
    duracion = timedelta(hours=2)
    pendiente = reservar(client, flujo_basico, futuro, duracion)
    assert pendiente.status_code == 201, pendiente.text
    cargar_version_preexistente(session_factory, flujo_basico, futuro, permitido=permitido)
    inicializar_base_datos(session_factory.kw["bind"])
    for inicio, codigo, limites in (
        (futuro - timedelta(days=1), 200, {"max_units": 2, "max_days": 3}),
        (futuro, estado, {"max_units": 1, "max_days": 2}),
    ):
        busqueda = client.get(
            "/inventory/availability",
            headers=encabezado(flujo_basico, "estudiante"),
            params={
                "item_card_id": flujo_basico["ficha"],
                "starts_at": inicio.isoformat(),
                "ends_at": (inicio + duracion).isoformat(),
            },
        )
        assert busqueda.status_code == codigo, busqueda.text
        if codigo == 200:
            assert busqueda.json()[0]["reservation_limits"] == limites
        nueva = reservar(client, flujo_basico, inicio, duracion)
        assert nueva.status_code == (201 if codigo == 200 else codigo), nueva.text
    decision = confirmar(client, flujo_basico, pendiente.json()["id"])
    assert decision.status_code == estado, decision.text
    if permitido:
        larga = reservar(client, flujo_basico, futuro + timedelta(days=1), timedelta(days=3))
        assert larga.status_code == 422, larga.text
        otra_unidad = unidad_adicional(client, flujo_basico, 2)
        sin_cupo = reservar(client, flujo_basico, futuro, duracion, unidad=otra_unidad)
        assert sin_cupo.status_code == 409, sin_cupo.text
    else:
        rechazo = client.post(
            f"/reservations/{pendiente.json()['id']}/decision",
            headers=encabezado(flujo_basico),
            json={"confirm": False, "reason": "Restricción vigente al inicio"},
        )
        assert rechazo.status_code == 200 and rechazo.json()["state"] == "RECHAZADA"


def test_version_sin_historial_conserva_el_permiso_de_la_regla(
    client: TestClient,
    flujo_basico: dict[str, str],
    session_factory: sessionmaker[Session],
) -> None:
    with session_factory.begin() as sesion:
        politica = sesion.scalar(
            select(PoliticaPrestamo).where(
                PoliticaPrestamo.tipo_bien_id == int(flujo_basico["tipo"]),
                PoliticaPrestamo.rol == Rol.ESTUDIANTE,
            )
        )
        regla = sesion.scalar(
            select(ReglasDelPrestamo).where(
                ReglasDelPrestamo.id_tipo_bien == int(flujo_basico["tipo"]),
                ReglasDelPrestamo.tipo_solicitante == "ESTUDIANTE",
            )
        )
        assert politica is not None and regla is not None
        regla.permitido = False
        sesion.execute(
            delete(VersionDeLaPolitica).where(VersionDeLaPolitica.id_politica == politica.id)
        )
    inicializar_base_datos(session_factory.kw["bind"])
    respuesta = reservar(client, flujo_basico, datetime.now(UTC) + timedelta(days=1))
    assert respuesta.status_code == 403, respuesta.text


def test_regla_interna_invalida_no_amplia_los_limites(
    client: TestClient, flujo_basico: dict[str, str], session_factory: sessionmaker[Session]
) -> None:
    inicio = datetime.now(UTC) + timedelta(days=1)
    cargar_version_preexistente(session_factory, flujo_basico, inicio - timedelta(hours=1), dias=4)
    respuesta = reservar(client, flujo_basico, inicio, timedelta(hours=2))
    assert respuesta.status_code == 409, respuesta.text


@pytest.mark.parametrize("dias,esperado", [(3, 201), (3.01, 422)])
def test_limite_estudiantes(
    client: TestClient, flujo_basico: dict[str, str], dias: float, esperado: int
) -> None:
    assert (
        reservar(
            client, flujo_basico, datetime.now(UTC) + timedelta(days=1), timedelta(days=dias)
        ).status_code
        == esperado
    )


@pytest.mark.parametrize("dias,esperado", [(7, 201), (7.01, 422)])
def test_limite_docentes(
    client: TestClient, flujo_basico: dict[str, str], dias: float, esperado: int
) -> None:
    crear_docente(client, flujo_basico)
    assert (
        reservar(
            client,
            flujo_basico,
            datetime.now(UTC) + timedelta(days=1),
            timedelta(days=dias),
            solicitante="docente",
        ).status_code
        == esperado
    )


def test_no_autoconfirmacion(client: TestClient, flujo_basico: dict[str, str]) -> None:
    crear_docente(client, flujo_basico, administrador=True)
    reserva = reservar(
        client, flujo_basico, datetime.now(UTC) + timedelta(days=1), solicitante="docente"
    )
    assert reserva.status_code == 201
    respuesta = client.post(
        f"/reservations/{reserva.json()['id']}/decision",
        headers=encabezado(flujo_basico, "docente"),
        json={"confirm": True},
    )
    assert respuesta.status_code == 403
    assert confirmar(client, flujo_basico, reserva.json()["id"]).status_code == 200


def test_cupo_de_dos_y_pendientes_no_consumen_cupo(
    client: TestClient, flujo_basico: dict[str, str]
) -> None:
    inicio = datetime.now(UTC) + timedelta(days=1)
    unidades = [
        flujo_basico["unidad"],
        unidad_adicional(client, flujo_basico, 2),
        unidad_adicional(client, flujo_basico, 3),
    ]
    solicitudes = [reservar(client, flujo_basico, inicio, unidad=unidad) for unidad in unidades]
    assert all(respuesta.status_code == 201 for respuesta in solicitudes)
    assert confirmar(client, flujo_basico, solicitudes[0].json()["id"]).status_code == 200
    assert confirmar(client, flujo_basico, solicitudes[1].json()["id"]).status_code == 200
    assert confirmar(client, flujo_basico, solicitudes[2].json()["id"]).status_code == 409


def test_cancelacion_titular_antes_y_admin_con_motivo(
    client: TestClient,
    flujo_basico: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    inicio = datetime.now(UTC) + timedelta(minutes=20)
    reserva = reservar(client, flujo_basico, inicio)
    assert reserva.status_code == 201
    identificador = reserva.json()["id"]
    mover_reloj(monkeypatch, inicio + timedelta(minutes=1))
    assert (
        client.post(
            f"/reservations/{identificador}/cancel", headers=encabezado(flujo_basico, "estudiante")
        ).status_code
        == 409
    )
    assert (
        client.post(
            f"/reservations/{identificador}/cancel", headers=encabezado(flujo_basico)
        ).status_code
        == 422
    )
    assert (
        client.post(
            f"/reservations/{identificador}/cancel",
            headers=encabezado(flujo_basico),
            params={"reason": "Mantenimiento"},
        ).status_code
        == 200
    )


def test_entrega_devolucion_y_trazabilidad_completas(
    client: TestClient,
    flujo_basico: dict[str, str],
    session_factory: sessionmaker[Session],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    inicio = datetime.now(UTC) + timedelta(minutes=20)
    reserva = reservar(client, flujo_basico, inicio, timedelta(hours=2))
    assert reserva.status_code == 201
    assert confirmar(client, flujo_basico, reserva.json()["id"]).status_code == 200
    with session_factory() as sesion:
        evento = sesion.scalar(
            select(EventoAuditoria).where(
                EventoAuditoria.accion == "RESERVA_CONFIRMADA",
                EventoAuditoria.entidad_id == reserva.json()["id"],
            )
        )
        assert evento is not None
        condiciones = evento.detalles["politica"]
    # Una restricción preexistente entró en vigor entre la reserva y la entrega.
    cargar_version_preexistente(session_factory, flujo_basico, inicio, permitido=False)
    mover_reloj(monkeypatch, inicio + timedelta(minutes=1))
    datos = {
        "origin_reservation_id": reserva.json()["id"],
        "due_at": (inicio + timedelta(hours=1)).isoformat(),
        "use_mode": "RETIRO",
        "delivered_condition": "Bueno",
        "delivered_accessories": ["Cargador"],
    }
    assert (
        client.post(
            "/loans", headers=encabezado(flujo_basico, "estudiante"), json=datos
        ).status_code
        == 403
    )
    entrega = client.post("/loans", headers=encabezado(flujo_basico), json=datos)
    assert entrega.status_code == 201, entrega.text
    assert entrega.json()["applied_policy"] == condiciones
    assert client.post("/loans", headers=encabezado(flujo_basico), json=datos).status_code == 409
    assert (
        client.get("/loans", headers=encabezado(flujo_basico, "estudiante")).json()[0]["id"]
        == entrega.json()["id"]
    )
    with session_factory() as sesion:
        for modelo in (
            PrestamoAprobadoDeReserva,
            EntregaDelPrestamo,
            RegistroBienesFisicosPrestamo,
        ):
            assert sesion.scalar(select(func.count()).select_from(modelo)) == 1
    mover_reloj(monkeypatch, inicio + timedelta(hours=1, minutes=2))
    assert client.get("/loans", headers=encabezado(flujo_basico)).json()[0]["state"] == "VENCIDO"
    retorno = {"condition": "Bueno", "accessories": ["Cargador"], "disposition": "DISPONIBLE"}
    devuelto = client.post(
        f"/loans/{entrega.json()['id']}/return", headers=encabezado(flujo_basico), json=retorno
    )
    assert devuelto.status_code == 200, devuelto.text
    assert devuelto.json()["state"] == "DEVUELTO"
    assert devuelto.json()["applied_policy"] == condiciones
    assert (
        client.post(
            f"/loans/{entrega.json()['id']}/return", headers=encabezado(flujo_basico), json=retorno
        ).status_code
        == 409
    )
    with session_factory() as sesion:
        assert sesion.scalar(select(func.count()).select_from(DevolucionDelPrestamo)) == 1
    assert (
        client.get("/inventory/units", headers=encabezado(flujo_basico)).json()[0]["state"]
        == "DISPONIBLE"
    )


def test_no_entregar_reserva_futura_o_pendiente(
    client: TestClient, flujo_basico: dict[str, str]
) -> None:
    inicio = datetime.now(UTC) + timedelta(days=1)
    reserva = reservar(client, flujo_basico, inicio)
    datos = {
        "origin_reservation_id": reserva.json()["id"],
        "due_at": (inicio + timedelta(hours=1)).isoformat(),
        "use_mode": "RETIRO",
        "delivered_condition": "Bueno",
    }
    assert client.post("/loans", headers=encabezado(flujo_basico), json=datos).status_code == 409
    assert confirmar(client, flujo_basico, reserva.json()["id"]).status_code == 200
    assert client.post("/loans", headers=encabezado(flujo_basico), json=datos).status_code == 409


def test_validacion_no_devuelve_contrasena(
    client: TestClient, flujo_basico: dict[str, str]
) -> None:
    secreto = "no-debe-aparecer-en-respuesta"
    respuesta = client.post("/people", headers=encabezado(flujo_basico), json={"password": secreto})
    assert respuesta.status_code == 422
    assert secreto not in respuesta.text
    assert all("input" not in error and "ctx" not in error for error in respuesta.json()["detail"])


def preparar_entrega(
    client: TestClient, flujo: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> tuple[str, datetime]:
    inicio = datetime.now(UTC) + timedelta(minutes=20)
    reserva = reservar(client, flujo, inicio, timedelta(hours=2))
    assert reserva.status_code == 201, reserva.text
    assert confirmar(client, flujo, reserva.json()["id"]).status_code == 200
    mover_reloj(monkeypatch, inicio + timedelta(minutes=1))
    entrega = client.post(
        "/loans",
        headers=encabezado(flujo),
        json={
            "origin_reservation_id": reserva.json()["id"],
            "due_at": (inicio + timedelta(hours=1)).isoformat(),
            "use_mode": "RETIRO",
            "delivered_condition": "Bueno",
        },
    )
    assert entrega.status_code == 201, entrega.text
    return entrega.json()["id"], inicio


def test_prestamos_privados_y_devolucion_de_persona_inactiva(
    client: TestClient,
    flujo_basico: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    identificador, _ = preparar_entrega(client, flujo_basico, monkeypatch)
    crear_docente(client, flujo_basico)
    assert client.get("/loans", headers=encabezado(flujo_basico, "docente")).json() == []
    assert len(client.get("/loans", headers=encabezado(flujo_basico, "estudiante")).json()) == 1
    respuesta = client.post(
        f"/people/{flujo_basico['persona']}/deactivate",
        headers=encabezado(flujo_basico),
    )
    assert respuesta.status_code == 200
    retorno = client.post(
        f"/loans/{identificador}/return",
        headers=encabezado(flujo_basico),
        json={"condition": "Bueno", "disposition": "MANTENIMIENTO"},
    )
    assert retorno.status_code == 200, retorno.text
    assert (
        client.get("/inventory/units", headers=encabezado(flujo_basico)).json()[0]["state"]
        == "MANTENIMIENTO"
    )


@pytest.mark.parametrize(
    "cambio",
    [
        {"disposition": "PRESTADA"},
        {"returned_at": "2000-01-01T00:00:00+00:00"},
        {"returned_at": "2099-01-01T00:00:00+00:00"},
        {"returned_at": "2026-01-01T00:00:00"},
        {"condition": "   "},
    ],
)
def test_devolucion_invalida_no_cierra_el_prestamo(
    client: TestClient,
    flujo_basico: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
    cambio: dict,
) -> None:
    identificador, _ = preparar_entrega(client, flujo_basico, monkeypatch)
    respuesta = client.post(
        f"/loans/{identificador}/return",
        headers=encabezado(flujo_basico),
        json={"condition": "Bueno", **cambio},
    )
    assert respuesta.status_code == 422, respuesta.text
    assert client.get("/loans", headers=encabezado(flujo_basico)).json()[0]["state"] == "ACTIVO"
    assert (
        client.get("/inventory/units", headers=encabezado(flujo_basico)).json()[0]["state"]
        == "PRESTADA"
    )


def test_estado_de_inventario_no_ignora_un_prestamo_abierto_historico(
    client: TestClient,
    flujo_basico: dict[str, str],
    session_factory: sessionmaker[Session],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    preparar_entrega(client, flujo_basico, monkeypatch)
    unidad_id = int(flujo_basico["unidad"])
    # Simula una importación antigua con un estado de inventario desactualizado.
    with session_factory.begin() as sesion:
        unidad = sesion.get(UnidadFisica, unidad_id)
        assert unidad is not None
        unidad.estado = EstadoUnidad.DISPONIBLE

    respuesta = client.patch(
        f"/inventory/units/{unidad_id}/state",
        headers=encabezado(flujo_basico),
        json={"state": "MANTENIMIENTO", "reason": "Revisión técnica"},
    )
    assert respuesta.status_code == 409, respuesta.text
    assert "préstamo abierto" in respuesta.json()["detail"]
    with session_factory() as sesion:
        unidad = sesion.get(UnidadFisica, unidad_id)
        assert unidad is not None and unidad.estado == EstadoUnidad.DISPONIBLE


def test_prestamo_vencido_mas_reserva_ocupan_el_cupo(
    client: TestClient,
    flujo_basico: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _, inicio = preparar_entrega(client, flujo_basico, monkeypatch)
    mover_reloj(monkeypatch, inicio + timedelta(hours=3))
    futuro = inicio + timedelta(days=1)
    segunda = unidad_adicional(client, flujo_basico, 2)
    tercera = unidad_adicional(client, flujo_basico, 3)
    reserva = reservar(client, flujo_basico, futuro, timedelta(hours=1), unidad=segunda)
    assert reserva.status_code == 201, reserva.text
    assert confirmar(client, flujo_basico, reserva.json()["id"]).status_code == 200
    # El préstamo vencido sigue abierto y la reserva confirmada ocupa el otro cupo.
    assert (
        reservar(client, flujo_basico, futuro, timedelta(hours=1), unidad=tercera).status_code
        == 409
    )


def test_cruces_y_limite_se_revisan_al_confirmar(
    client: TestClient,
    flujo_basico: dict[str, str],
) -> None:
    inicio = datetime.now(UTC) + timedelta(days=1)
    primera = reservar(client, flujo_basico, inicio, timedelta(hours=2))
    cruzada = reservar(client, flujo_basico, inicio + timedelta(hours=1), timedelta(hours=2))
    assert primera.status_code == cruzada.status_code == 201
    assert confirmar(client, flujo_basico, primera.json()["id"]).status_code == 200
    assert confirmar(client, flujo_basico, cruzada.json()["id"]).status_code == 409
    consecutiva = reservar(client, flujo_basico, inicio + timedelta(hours=2), timedelta(hours=2))
    assert consecutiva.status_code == 201, consecutiva.text
    assert confirmar(client, flujo_basico, consecutiva.json()["id"]).status_code == 200


def test_categoria_inactiva_y_politica_vencida_no_se_eluden(
    client: TestClient,
    flujo_basico: dict[str, str],
    session_factory: sessionmaker[Session],
) -> None:
    inicio = datetime.now(UTC) + timedelta(days=1)
    with session_factory.begin() as sesion:
        categoria = sesion.get(Categoria, int(flujo_basico["categoria"]))
        assert categoria is not None
        categoria.activo = False
    assert reservar(client, flujo_basico, inicio).status_code == 409
    with session_factory.begin() as sesion:
        categoria = sesion.get(Categoria, int(flujo_basico["categoria"]))
        assert categoria is not None
        categoria.activo = True
        for politica in sesion.scalars(select(PoliticaPrestamo)):
            politica.vigente_hasta = datetime.now(UTC)
    inicializar_base_datos(session_factory.kw["bind"])
    assert reservar(client, flujo_basico, inicio).status_code == 409


def test_entrega_no_puede_extender_el_horario_confirmado(
    client: TestClient,
    flujo_basico: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    inicio = datetime.now(UTC) + timedelta(minutes=20)
    reserva = reservar(client, flujo_basico, inicio, timedelta(hours=1))
    assert confirmar(client, flujo_basico, reserva.json()["id"]).status_code == 200
    mover_reloj(monkeypatch, inicio + timedelta(minutes=1))
    respuesta = client.post(
        "/loans",
        headers=encabezado(flujo_basico),
        json={
            "origin_reservation_id": reserva.json()["id"],
            "due_at": (inicio + timedelta(hours=2)).isoformat(),
            "use_mode": "RETIRO",
            "delivered_condition": "Bueno",
        },
    )
    assert respuesta.status_code == 422
    assert client.get("/loans", headers=encabezado(flujo_basico)).json() == []
