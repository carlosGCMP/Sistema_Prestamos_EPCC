"""HTTP routes for the current basic implementation scope."""

from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Query, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import joinedload
from starlette.requests import Request

from app.application import catalogo
from app.application.catalogo import new_category, new_item, new_item_type, new_unit
from app.application.comun import UseCaseError
from app.application.reservas import cancel_reservation, create_reservation, decide_reservation
from app.application.schemas import (
    CategoryCreate,
    CategoryOut,
    Id,
    InventoryRegistration,
    ItemCreate,
    ItemOut,
    PersonCreate,
    PersonEdit,
    PersonOut,
    ReservationCreate,
    ReservationDecision,
    ReservationOut,
    RoleChange,
    TokenResponse,
    TypeCreate,
    TypeOut,
    UnitCreate,
    UnitDisposition,
    UnitOut,
    UnitPublicOut,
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
    Bien,
    Category,
    ItemCard,
    ItemType,
    Person,
    PersonState,
    PhysicalUnit,
    Reservation,
    Role,
    Solicitante,
    StudentProfile,
    TeacherProfile,
    UnitState,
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


@router.post(
    "/inventory/categories", response_model=CategoryOut, status_code=201, tags=["catálogo"]
)
def create_category(data: CategoryCreate, actor: AdminActor, session: SessionDep) -> Category:
    return new_category(session, data.name, data.description, actor, data.item_type_id)


@router.get("/inventory/categories", response_model=list[CategoryOut], tags=["catálogo"])
def list_categories(_actor: MemberActor, session: SessionDep) -> list[Category]:
    return list(session.scalars(select(Category).order_by(Category.name)).all())


@router.post("/inventory/types", response_model=TypeOut, status_code=201, tags=["catálogo"])
def create_type(data: TypeCreate, actor: AdminActor, session: SessionDep) -> ItemType:
    return new_item_type(session, data.name, data.lendable, actor)


@router.get("/inventory/types", response_model=list[TypeOut], tags=["catálogo"])
def list_types(_actor: MemberActor, session: SessionDep) -> list[ItemType]:
    return list(session.scalars(select(ItemType).order_by(ItemType.name)).all())


@router.post("/inventory/items", response_model=ItemOut, status_code=201, tags=["catálogo"])
def create_item(data: ItemCreate, actor: AdminActor, session: SessionDep) -> ItemCard:
    return new_item(session, data, actor)


@router.get("/inventory/items", response_model=list[ItemOut], tags=["catálogo"])
def list_items(
    _actor: MemberActor, session: SessionDep, without_unit: bool = False
) -> list[ItemCard]:
    statement = select(ItemCard).where(ItemCard.active.is_(True))
    if without_unit:
        statement = statement.where(~ItemCard.units.any())
    return list(session.scalars(statement.order_by(ItemCard.name)))


@router.post("/inventory/units", response_model=UnitOut, status_code=201, tags=["inventario"])
def create_unit(data: UnitCreate, actor: AdminActor, session: SessionDep) -> PhysicalUnit:
    return new_unit(session, data, actor)


@router.get("/inventory/units", response_model=list[UnitOut | UnitPublicOut], tags=["inventario"])
def list_units(
    actor: MemberActor,
    session: SessionDep,
    search: str | None = Query(default=None, min_length=1, max_length=100),
    state: UnitState | None = None,
    item_type_id: Id | None = None,
    limit: int = Query(default=100, ge=1, le=500),
) -> list[UnitPublicOut]:
    statement = select(PhysicalUnit).options(
        joinedload(PhysicalUnit.item_card).joinedload(ItemCard.bien).joinedload(Bien.category)
    )
    if search or item_type_id is not None:
        statement = statement.join(ItemCard).join(Bien)
    if search:
        texto = f"%{search.strip()}%"
        statement = statement.where(
            or_(PhysicalUnit.inventory_code.ilike(texto), Bien.name.ilike(texto))
        )
    if state is not None:
        statement = statement.where(PhysicalUnit.state == state)
    if item_type_id is not None:
        statement = statement.join(Category).where(Category.item_type_id == item_type_id)
    esquema = UnitOut if actor.is_admin else UnitPublicOut
    return [
        esquema.model_validate(unidad)
        for unidad in session.scalars(statement.order_by(PhysicalUnit.inventory_code).limit(limit))
    ]


@router.post("/inventory/register", response_model=UnitOut, status_code=201, tags=["inventario"])
def register_item(
    data: InventoryRegistration, actor: AdminActor, session: SessionDep
) -> PhysicalUnit:
    return catalogo.registrar_bien(session, data, actor)


@router.get("/inventory/availability", response_model=list[UnitPublicOut], tags=["inventario"])
def availability(
    starts_at: datetime,
    ends_at: datetime,
    actor: MemberActor,
    session: SessionDep,
    search: str | None = Query(default=None, max_length=100),
) -> list[PhysicalUnit]:
    return catalogo.disponibles(session, actor, starts_at, ends_at, search)


@router.patch("/inventory/units/{unit_id}/state", response_model=UnitOut, tags=["inventario"])
def change_unit_state(
    unit_id: Id, data: UnitDisposition, actor: AdminActor, session: SessionDep
) -> PhysicalUnit:
    return catalogo.cambiar_estado(session, unit_id, data, actor)


@router.post("/reservations", response_model=ReservationOut, status_code=201, tags=["reservas"])
def request_reservation(
    data: ReservationCreate, actor: MemberActor, session: SessionDep
) -> Reservation:
    return create_reservation(
        session, actor, data.unit_id, data.starts_at, data.ends_at, data.intended_use
    )


@router.get("/reservations", response_model=list[ReservationOut], tags=["reservas"])
def list_reservations(
    actor: MemberActor,
    session: SessionDep,
    limit: int = Query(default=100, ge=1, le=500),
) -> list[Reservation]:
    # El listado se puede mostrar sin consultar otro catálogo paginado.
    statement = select(Reservation).options(
        joinedload(Reservation.applicant).joinedload(Solicitante.person),
        joinedload(Reservation.unit).joinedload(PhysicalUnit.item_card).joinedload(ItemCard.bien),
    )
    if not actor.is_admin:
        if actor.applicant is None:
            return []
        statement = statement.where(Reservation.applicant_id == actor.applicant.id)
    return list(
        session.scalars(statement.order_by(Reservation.starts_at.desc()).limit(limit)).all()
    )


@router.post(
    "/reservations/{reservation_id}/decision",
    response_model=ReservationOut,
    tags=["reservas"],
)
def decide_reservation_route(
    reservation_id: Id,
    data: ReservationDecision,
    actor: AdminActor,
    session: SessionDep,
) -> Reservation:
    return decide_reservation(session, reservation_id, actor, data.confirm, data.reason)


@router.post(
    "/reservations/{reservation_id}/cancel",
    response_model=ReservationOut,
    tags=["reservas"],
)
def cancel_reservation_route(
    reservation_id: Id,
    actor: MemberActor,
    session: SessionDep,
    reason: str | None = Query(default=None, max_length=1000),
) -> Reservation:
    return cancel_reservation(session, reservation_id, actor, reason)


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(
        _request: Request, error: RequestValidationError
    ) -> JSONResponse:
        # No devolver el cuerpo recibido: puede contener la contraseña temporal.
        detalles = [
            {"loc": list(detalle["loc"]), "msg": detalle["msg"], "type": detalle["type"]}
            for detalle in error.errors()
        ]
        return JSONResponse(status_code=422, content={"detail": detalles})

    @app.exception_handler(UseCaseError)
    async def use_case_error_handler(_request: Request, error: UseCaseError) -> JSONResponse:
        return JSONResponse(status_code=error.status_code, content={"detail": error.detail})

    @app.exception_handler(IntegrityError)
    async def integrity_error_handler(_request: Request, _error: IntegrityError) -> JSONResponse:
        return JSONResponse(
            status_code=409,
            content={"detail": "La operación viola una regla de unicidad o integridad"},
        )
