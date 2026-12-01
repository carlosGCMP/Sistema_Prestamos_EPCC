from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.core.seguridad import calcular_hash_contrasena, invalidar_sesiones
from app.infrastructure.modelos import Administrador, Cuenta, Persona, Rol


def test_health_and_openapi(client) -> None:  # type: ignore[no-untyped-def]
    assert client.get("/health").json() == {"status": "ok"}
    esquema = client.get("/openapi.json").json()
    assert "/inventory/types" in esquema["paths"]
    assert "/reservations/{reservation_id}/decision" in esquema["paths"]
    assert esquema["paths"]["/auth/token"]["post"]["operationId"] == "login_auth_token_post"


def test_login_and_role_protected_profile(client, session_factory: sessionmaker[Session]) -> None:
    with session_factory.begin() as session:
        person = Persona(
            cui="cui-admin",
            tipo_documento="DNI",
            numero_documento="12345678",
            nombre_completo="Administradora EPCC",
            correo_institucional="admin@epcc.edu.pe",
            rol=Rol.ADMINISTRATIVO,
            afiliacion="EPCC",
            fecha_inicio=date(2026, 1, 1),
        )
        session.add(person)
        session.flush()
        account = Cuenta(
            persona_id=person.id,
            usuario="admin",
            hash_contrasena=calcular_hash_contrasena("una-clave-segura-2026"),
        )
        account.administrador = Administrador()
        session.add(account)

    response = client.post(
        "/auth/token", data={"username": "admin", "password": "una-clave-segura-2026"}
    )
    assert response.status_code == 200
    headers = {"Authorization": f"Bearer {response.json()['access_token']}"}
    assert client.get("/me", headers=headers).status_code == 200
    assert client.post("/auth/logout", headers=headers).status_code == 204
    assert client.get("/me", headers=headers).status_code == 401


def test_login_rejects_wrong_password(client, session_factory: sessionmaker[Session]) -> None:
    with session_factory.begin() as session:
        person = Persona(
            cui="cui-admin",
            tipo_documento="DNI",
            numero_documento="12345678",
            nombre_completo="Administradora EPCC",
            correo_institucional="admin@epcc.edu.pe",
            rol=Rol.ADMINISTRATIVO,
            afiliacion="EPCC",
            fecha_inicio=date(2026, 1, 1),
        )
        session.add(person)
        session.flush()
        session.add(
            Cuenta(
                persona_id=person.id,
                usuario="admin",
                hash_contrasena=calcular_hash_contrasena("una-clave-segura-2026"),
            )
        )
    response = client.post("/auth/token", data={"username": "admin", "password": "incorrecta"})
    assert response.status_code == 401


def test_invalidaciones_de_sesion_no_pierden_incrementos(
    flujo_basico: dict[str, str], session_factory: sessionmaker[Session]
) -> None:
    consulta = select(Cuenta).where(Cuenta.usuario == "admin")
    with session_factory() as primera, session_factory() as segunda:
        cuenta_primera = primera.scalars(consulta).one()
        cuenta_segunda = segunda.scalars(consulta).one()
        version = cuenta_segunda.version_sesion
        invalidar_sesiones(primera, cuenta_primera)
        primera.commit()
        invalidar_sesiones(segunda, cuenta_segunda)
        segunda.commit()
    with session_factory() as sesion:
        assert sesion.scalars(consulta).one().version_sesion == version + 2


def test_administrative_affiliation_does_not_grant_inventory_permissions(
    client, session_factory: sessionmaker[Session]
) -> None:  # type: ignore[no-untyped-def]
    with session_factory.begin() as session:
        person = Persona(
            cui="cui-administrative",
            tipo_documento="DNI",
            numero_documento="87654321",
            nombre_completo="Personal administrativo",
            correo_institucional="staff@epcc.edu.pe",
            rol=Rol.ADMINISTRATIVO,
            afiliacion="EPCC",
            fecha_inicio=date(2026, 1, 1),
        )
        session.add(person)
        session.flush()
        session.add(
            Cuenta(
                persona_id=person.id,
                usuario="staff",
                hash_contrasena=calcular_hash_contrasena("una-clave-segura-2026"),
            )
        )
    response = client.post(
        "/auth/token", data={"username": "staff", "password": "una-clave-segura-2026"}
    )
    headers = {"Authorization": f"Bearer {response.json()['access_token']}"}
    assert response.status_code == 200
    assert client.get("/me", headers=headers).status_code == 200
    assert (
        client.post(
            "/inventory/categories", headers=headers, json={"name": "No autorizado"}
        ).status_code
        == 403
    )
