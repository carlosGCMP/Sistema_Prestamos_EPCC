"""Autenticación, cuentas y perfiles."""

from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import or_, select

from app.application.schemas import (
    Id,
    PersonCreate,
    PersonEdit,
    PersonOut,
    RoleChange,
    TokenResponse,
)
from app.application.usuarios import cambiar_rol, create_person, deactivate_account, editar_persona
from app.core.security import (
    AdminActor,
    CurrentAccount,
    MemberActor,
    SessionDep,
    create_access_token,
    verify_password,
)
from app.core.settings import get_settings
from app.infrastructure.models import (
    Account,
    Person,
    PersonState,
    Role,
    StudentProfile,
    TeacherProfile,
)

router = APIRouter()


@router.post("/auth/token", response_model=TokenResponse, tags=["usuarios"])
def login(
    form: Annotated[OAuth2PasswordRequestForm, Depends()], session: SessionDep
) -> TokenResponse:
    account = session.scalar(select(Account).where(Account.username == form.username))
    if (
        account is None
        or not account.active
        or account.person.state != PersonState.ACTIVE
        or not verify_password(form.password, account.password_hash)
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Usuario o contraseña incorrectos",
            headers={"WWW-Authenticate": "Bearer"},
        )
    account.last_login_at = datetime.now(UTC)
    return TokenResponse(
        access_token=create_access_token(account),
        expires_in=get_settings().access_token_minutes * 60,
    )


@router.post("/auth/logout", status_code=204, tags=["usuarios"])
def logout(account: CurrentAccount) -> None:
    account.session_version += 1


@router.get("/me", response_model=PersonOut, tags=["usuarios"])
def me(actor: MemberActor) -> Person:
    return actor


@router.post("/people", response_model=PersonOut, status_code=201, tags=["usuarios"])
def register_person(data: PersonCreate, actor: AdminActor, session: SessionDep) -> Person:
    return create_person(session, data, actor)


@router.get("/people", response_model=list[PersonOut], tags=["usuarios"])
def list_people(
    _actor: AdminActor,
    session: SessionDep,
    state: PersonState | None = None,
    role: Role | None = None,
    search: str | None = Query(default=None, max_length=100),
    limit: int = Query(default=100, ge=1, le=500),
) -> list[Person]:
    statement = select(Person)
    if role is not None:
        statement = statement.where(Person.role == role)
    if search:
        termino = f"%{search.strip()}%"
        statement = statement.where(
            or_(
                Person.full_name.ilike(termino),
                Person.cui.ilike(termino),
                Person.student_profile.has(StudentProfile.university_code.ilike(termino)),
                Person.teacher_profile.has(TeacherProfile.institutional_code.ilike(termino)),
            )
        )
    if state is not None:
        statement = statement.where(Person.state == state)
    return list(session.scalars(statement.order_by(Person.full_name).limit(limit)).all())


@router.get("/people/{person_id}", response_model=PersonOut, tags=["usuarios"])
def get_person(person_id: Id, _actor: AdminActor, session: SessionDep) -> Person:
    person = session.get(Person, person_id)
    if person is None:
        raise HTTPException(status_code=404, detail="Persona no encontrada")
    return person


@router.patch("/people/{person_id}", response_model=PersonOut, tags=["usuarios"])
def edit_person(person_id: Id, data: PersonEdit, actor: AdminActor, session: SessionDep) -> Person:
    return editar_persona(session, person_id, data, actor)


@router.patch("/people/{person_id}/role", response_model=PersonOut, tags=["usuarios"])
def change_role(person_id: Id, data: RoleChange, actor: AdminActor, session: SessionDep) -> Person:
    return cambiar_rol(session, person_id, data, actor)


@router.post("/people/{person_id}/deactivate", response_model=PersonOut, tags=["usuarios"])
def deactivate_person(person_id: Id, actor: AdminActor, session: SessionDep) -> Person:
    return deactivate_account(session, person_id, actor)
