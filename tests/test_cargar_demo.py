"""La entrega demo es repetible y nunca requiere la base real del desarrollador."""

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import (
    Column,
    Engine,
    Integer,
    MetaData,
    Table,
    create_engine,
    event,
    func,
    inspect,
    select,
)
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.main as main
from app import cargar_demo
from app.application.comun import dentro_del_horario
from app.application.datos_demo import CLAVE_ADMIN_DEMO, CLAVE_DEMO, USUARIOS_DEMO
from app.application.esquemas import AltaPersona
from app.application.usuarios import crear_persona
from app.core.configuracion import Configuracion
from app.core.seguridad import verificar_contrasena
from app.infrastructure import base_datos
from app.infrastructure.base_datos import inicializar_base_datos
from app.infrastructure.modelos import (
    Cuenta,
    EstadoPrestamo,
    EstadoReserva,
    EstadoUnidad,
    EventoAuditoria,
    InformacionAcademica,
    PerfilEstudiante,
    Persona,
    PoliticaPrestamo,
    Prestamo,
    Reserva,
    Rol,
    TipoBien,
    UnidadFisica,
)
from app.infrastructure.modelos_sql import (
    DevolucionDelPrestamo,
    EntregaDelPrestamo,
    MatriculaRealizada,
    PrestamoAprobadoDeReserva,
    RegistroBienesFisicosPrestamo,
    RegistroDeReserva,
    SemestreAcademico,
)
from app.infrastructure.seguridad_demo import ACCION_DEMO, CargaDemoRechazada


@pytest.fixture
def motor_demo() -> Iterator[Engine]:
    motor = create_engine(
        "sqlite+pysqlite:///:memory:",
        poolclass=StaticPool,
        connect_args={"check_same_thread": False},
    )

    @event.listens_for(motor, "connect")
    def activar_claves(conexion, _registro):  # type: ignore[no-untyped-def]
        conexion.execute("PRAGMA foreign_keys=ON")

    try:
        yield motor
    finally:
        motor.dispose()


def foto(motor: Engine) -> dict:
    tablas = MetaData()
    tablas.reflect(bind=motor)
    with motor.connect() as conexion:
        return {
            t.name: list(conexion.execute(select(t)).mappings()) for t in tablas.tables.values()
        }


RELOJ_DEMO = datetime(2026, 11, 24, 15, tzinfo=UTC)


@pytest.fixture(autouse=True)
def reloj_demo(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.application import datos_demo, prestamos, reservas

    for modulo in (datos_demo, reservas, prestamos):
        monkeypatch.setattr(modulo, "ahora", lambda: RELOJ_DEMO)


@pytest.mark.parametrize("dia", [20, 21, 22])
def test_carga_fuera_del_horario_reserva_el_siguiente_turno(
    motor_demo: Engine, monkeypatch: pytest.MonkeyPatch, dia: int
) -> None:
    from app.application import datos_demo, reservas

    instante = datetime(2026, 11, dia, 0, 30, tzinfo=UTC) + timedelta(days=1)
    for modulo in (datos_demo, reservas):
        monkeypatch.setattr(modulo, "ahora", lambda: instante)

    assert cargar_demo.cargar_demo(motor_demo) is True
    with Session(motor_demo) as sesion:
        reservas_demo = sesion.scalars(select(Reserva)).all()
        assert all(dentro_del_horario(r.inicio) for r in reservas_demo)
        assert all(dentro_del_horario(r.fin) for r in reservas_demo)
        programada = sesion.scalar(
            select(Reserva)
            .join(UnidadFisica, UnidadFisica.id == Reserva.unidad_id)
            .where(UnidadFisica.codigo_inventario == "DEMO-LAP-002")
        )
        assert programada is not None
        assert programada.inicio == datetime(2026, 11, 23, 12, tzinfo=UTC)


def test_carga_completa_con_relaciones_fechas_y_claves_seguras(motor_demo: Engine) -> None:
    antes = RELOJ_DEMO
    assert cargar_demo.cargar_demo(motor_demo) is True
    assert len(inspect(motor_demo).get_table_names()) == 45
    with Session(motor_demo) as sesion:
        cantidades = {
            Persona: 4,
            Cuenta: 4,
            TipoBien: 2,
            UnidadFisica: 6,
            PoliticaPrestamo: 4,
            Reserva: 5,
            Prestamo: 2,
            RegistroDeReserva: 4,
            PrestamoAprobadoDeReserva: 2,
            EntregaDelPrestamo: 2,
            RegistroBienesFisicosPrestamo: 2,
            DevolucionDelPrestamo: 1,
            SemestreAcademico: 0,
            InformacionAcademica: 0,
            MatriculaRealizada: 0,
        }
        for modelo, cantidad in cantidades.items():
            assert sesion.scalar(select(func.count()).select_from(modelo)) == cantidad
        cuentas = list(sesion.scalars(select(Cuenta)))
        assert {c.usuario for c in cuentas} == set(USUARIOS_DEMO)
        assert USUARIOS_DEMO[0] == "admin"
        assert CLAVE_ADMIN_DEMO == "contra123456"
        for cuenta in cuentas:
            clave = CLAVE_ADMIN_DEMO if cuenta.usuario == "admin" else CLAVE_DEMO
            assert cuenta.hash_contrasena != clave and verificar_contrasena(
                clave, cuenta.hash_contrasena
            )
        assert len({c.hash_contrasena for c in cuentas}) == 4
        assert sum(c.persona.es_admin for c in cuentas) == 1
        assert {p.duracion_maxima for p in sesion.scalars(select(PoliticaPrestamo))} == {3, 7}
        assert {p.estado for p in sesion.scalars(select(Prestamo))} == {
            EstadoPrestamo.ACTIVO,
            EstadoPrestamo.DEVUELTO,
        }
        for reserva in sesion.scalars(select(Reserva)):
            assert reserva.inicio.tzinfo is not None and reserva.fin.tzinfo is not None
            assert reserva.fin - reserva.inicio <= timedelta(days=7)
        lista = sesion.scalar(
            select(Reserva)
            .join(UnidadFisica)
            .where(
                UnidadFisica.codigo_inventario == "DEMO-LAP-002",
            )
        )
        assert lista is not None and lista.estado == EstadoReserva.CONFIRMADA
        assert lista.inicio <= antes < lista.fin


@pytest.mark.parametrize("inicializada", [False, True])
def test_segunda_carga_no_duplica_ni_reescribe(motor_demo: Engine, inicializada: bool) -> None:
    if inicializada:
        inicializar_base_datos(motor_demo)
    cargar_demo.cargar_demo(motor_demo)
    original = foto(motor_demo)
    assert cargar_demo.cargar_demo(motor_demo) is False
    assert foto(motor_demo) == original


@pytest.mark.parametrize("solo_inventario", [False, True])
def test_rechaza_datos_previos_sin_sembrar_politicas_ni_cambiar_filas(
    motor_demo: Engine,
    solo_inventario: bool,
) -> None:
    inicializar_base_datos(motor_demo)
    with Session(motor_demo) as sesion, sesion.begin():
        if solo_inventario:
            sesion.add(TipoBien(nombre="Inventario anterior"))
        else:
            crear_persona(
                sesion,
                AltaPersona(
                    tipo_documento="DNI",
                    numero_documento="87654321",
                    nombres="Persona",
                    apellidos="Existente",
                    correo_institucional="persona@example.test",
                    rol=Rol.ADMINISTRATIVO,
                    es_admin=True,
                    afiliacion="EPCC",
                    fecha_inicio=datetime.now(UTC).date(),
                    usuario="admin",
                    contrasena="clave-real-no-tocar",
                ),
                None,
            )
    original = foto(motor_demo)
    with pytest.raises(CargaDemoRechazada, match="datos previos"):
        cargar_demo.cargar_demo(motor_demo)
    assert foto(motor_demo) == original


def test_rechaza_esquemas_ajenos_antes_de_crear_tablas(motor_demo: Engine) -> None:
    tabla = Table("datos_anteriores", MetaData(), Column("id", Integer, primary_key=True))
    tabla.create(motor_demo)
    with motor_demo.begin() as conexion:
        conexion.execute(tabla.insert().values(id=1))
    with pytest.raises(CargaDemoRechazada):
        cargar_demo.cargar_demo(motor_demo)
    assert inspect(motor_demo).get_table_names() == ["datos_anteriores"]
    assert foto(motor_demo) == {"datos_anteriores": [{"id": 1}]}


def test_version_anterior_no_cambia_cuentas_existentes(motor_demo: Engine) -> None:
    cargar_demo.cargar_demo(motor_demo)
    with Session(motor_demo) as sesion, sesion.begin():
        marca = sesion.scalar(select(EventoAuditoria).where(EventoAuditoria.accion == ACCION_DEMO))
        assert marca is not None
        marca.entidad_id = "epcc-demo-v1"
    original = foto(motor_demo)
    with pytest.raises(CargaDemoRechazada):
        cargar_demo.cargar_demo(motor_demo)
    assert foto(motor_demo) == original


@pytest.mark.parametrize("alteracion", ["nueva_persona", "editar_persona", "marca_invalida"])
def test_rechaza_demo_alterada_sin_restaurar_ni_borrar(
    motor_demo: Engine,
    alteracion: str,
) -> None:
    cargar_demo.cargar_demo(motor_demo)
    with Session(motor_demo) as sesion, sesion.begin():
        if alteracion == "nueva_persona":
            sesion.add(
                Persona(
                    nombres="Otra",
                    apellidos="Persona",
                    tipo_documento="DNI",
                    numero_documento="12345678",
                    correo_institucional="otra@example.test",
                    rol=Rol.ADMINISTRATIVO,
                    afiliacion="EPCC",
                    fecha_inicio=datetime.now(UTC).date(),
                )
            )
        elif alteracion == "editar_persona":
            persona = sesion.scalar(select(Persona))
            assert persona is not None
            persona.nombres = "Datos modificados"
        else:
            marca = sesion.scalar(
                select(EventoAuditoria).where(EventoAuditoria.accion == ACCION_DEMO)
            )
            assert marca is not None
            marca.descripcion = "no es JSON"
    original = foto(motor_demo)
    with pytest.raises(CargaDemoRechazada):
        cargar_demo.cargar_demo(motor_demo)
    assert foto(motor_demo) == original


def test_carga_evaluacion_cumple_los_minimos_y_preserva_el_destino(motor_demo: Engine) -> None:
    assert cargar_demo.cargar_demo(motor_demo, evaluacion=True) is True
    with Session(motor_demo) as sesion:
        roles = dict(sesion.execute(select(Persona.rol, func.count()).group_by(Persona.rol)).all())
        assert roles == {Rol.ESTUDIANTE: 2, Rol.DOCENTE: 5, Rol.ADMINISTRATIVO: 2}
        estados = dict(
            sesion.execute(
                select(UnidadFisica.estado, func.count()).group_by(UnidadFisica.estado)
            ).all()
        )
        assert estados == {EstadoUnidad.DISPONIBLE: 15, EstadoUnidad.PRESTADA: 5}
        abiertas = sesion.scalars(
            select(Prestamo).where(Prestamo.estado == EstadoPrestamo.ACTIVO)
        ).all()
        assert len({prestamo.unidad_id for prestamo in abiertas}) == 5
    assert cargar_demo.cargar_demo(motor_demo, evaluacion=True) is False
    with pytest.raises(CargaDemoRechazada):
        cargar_demo.cargar_demo(motor_demo)


def test_error_revierte_la_carga_completa(
    motor_demo: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    crear = cargar_demo.crear_datos

    def fallar(sesion: Session, *, evaluacion: bool) -> None:
        crear(sesion, evaluacion=evaluacion)
        raise RuntimeError("Fallo simulado después de crear los datos")

    monkeypatch.setattr(cargar_demo, "crear_datos", fallar)
    with pytest.raises(RuntimeError):
        cargar_demo.cargar_demo(motor_demo)
    assert all(not filas for filas in foto(motor_demo).values())
    monkeypatch.setattr(cargar_demo, "crear_datos", crear)
    assert cargar_demo.cargar_demo(motor_demo) is True


def test_datos_utilizables_desde_la_api(
    motor_demo: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    cargar_demo.cargar_demo(motor_demo)
    fabrica = sessionmaker(bind=motor_demo, expire_on_commit=False, autoflush=False)
    monkeypatch.setattr(base_datos, "crear_sesion", fabrica)
    monkeypatch.setattr(main, "inicializar_base_datos", lambda: inicializar_base_datos(motor_demo))
    with TestClient(main.app) as client:
        tokens = {}
        for usuario in USUARIOS_DEMO:
            clave = CLAVE_ADMIN_DEMO if usuario == "admin" else CLAVE_DEMO
            iniciar_sesion = client.post(
                "/auth/token", data={"username": usuario, "password": clave}
            )
            assert iniciar_sesion.status_code == 200, iniciar_sesion.text
            tokens[usuario] = {"Authorization": "Bearer " + iniciar_sesion.json()["access_token"]}
        assert (
            client.post(
                "/auth/token",
                data={
                    "username": "admin",
                    "password": CLAVE_DEMO,
                },
            ).status_code
            == 401
        )
        assert (
            client.post(
                "/auth/token",
                data={
                    "username": "demo_admin",
                    "password": CLAVE_ADMIN_DEMO,
                },
            ).status_code
            == 401
        )
        # Iniciar sesión no invalida la marca ni vuelve a escribir los datos.
        assert cargar_demo.cargar_demo(motor_demo) is False
        admin = tokens["admin"]
        estudiante = tokens["demo_estudiante1"]
        assert len(client.get("/loans", headers=admin).json()) == 2
        assert len(client.get("/loans", headers=estudiante).json()) == 1
        perfil = client.get("/me", headers=estudiante).json()
        assert perfil["cui"] == "DEMO-CUI-2"
        with fabrica() as sesion:
            estudiante_demo = sesion.get(PerfilEstudiante, int(perfil["applicant_id"]))
            assert estudiante_demo is not None
            assert estudiante_demo.programa == "Ciencia de la Computación"
            assert estudiante_demo.semestre == 5
        unidades = client.get("/inventory/units", headers=admin).json()
        unidad = next(u for u in unidades if u["inventory_code"] == "DEMO-LAP-002")
        reservas = client.get("/reservations", headers=admin).json()
        reserva = next(r for r in reservas if r["unit_id"] == unidad["id"])
        entrega = client.post(
            "/loans",
            headers=admin,
            json={
                "origin_reservation_id": reserva["id"],
                "due_at": reserva["ends_at"],
                "use_mode": "RETIRO",
                "delivered_condition": "Bueno",
            },
        )
        assert entrega.status_code == 201, entrega.text
        retorno = client.post(
            f"/loans/{entrega.json()['id']}/return",
            headers=admin,
            json={"condition": "Bueno", "disposition": EstadoUnidad.DISPONIBLE},
        )
        assert retorno.status_code == 200, retorno.text


def test_no_se_permite_en_produccion(monkeypatch: pytest.MonkeyPatch) -> None:
    conectar = Mock()
    monkeypatch.setattr(cargar_demo, "obtener_motor", conectar)
    monkeypatch.setattr(
        cargar_demo, "obtener_configuracion", lambda: Configuracion(app_env="production")
    )
    with pytest.raises(SystemExit, match="APP_ENV=development"):
        cargar_demo.main()
    conectar.assert_not_called()


def test_comando_informa_sin_mostrar_secretos(
    motor_demo: Engine,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(cargar_demo, "obtener_motor", lambda: motor_demo)
    monkeypatch.setattr(
        cargar_demo, "obtener_configuracion", lambda: Configuracion(app_env="development")
    )
    cargar_demo.main()
    salida = capsys.readouterr().out
    assert "Datos de demostración creados" in salida
    assert "docs/datos-demo.md" in salida
    assert CLAVE_DEMO not in salida
    assert CLAVE_ADMIN_DEMO not in salida
