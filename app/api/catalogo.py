"""Catálogo, inventario y disponibilidad."""

from datetime import date, datetime

from fastapi import APIRouter, Query
from sqlalchemy import or_, select
from sqlalchemy.orm import joinedload

from app.application import catalogo
from app.application.catalogo import new_category, new_item, new_item_type, new_unit
from app.application.schemas import (
    CategoryCreate,
    CategoryOut,
    Id,
    InventoryRegistration,
    ItemCreate,
    ItemOut,
    ReservationSlot,
    TypeCreate,
    TypeOut,
    UnitCreate,
    UnitDisposition,
    UnitOut,
    UnitPublicOut,
)
from app.core.reglas import MINUTOS_MINIMOS_RESERVA
from app.core.security import AdminActor, MemberActor, SessionDep
from app.infrastructure.models import Bien, Category, ItemCard, ItemType, PhysicalUnit, UnitState

router = APIRouter()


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
    item_card_id: Id | None = None,
) -> list[PhysicalUnit]:
    return catalogo.disponibles(session, actor, starts_at, ends_at, search, item_card_id)


@router.get(
    "/inventory/availability/slots", response_model=list[ReservationSlot], tags=["inventario"]
)
def availability_slots(
    day: date,
    item_card_id: Id,
    actor: MemberActor,
    session: SessionDep,
    minutes: int = Query(ge=MINUTOS_MINIMOS_RESERVA, le=540),
) -> list[ReservationSlot]:
    return catalogo.horarios_disponibles(session, actor, day, minutes, item_card_id)


@router.patch("/inventory/units/{unit_id}/state", response_model=UnitOut, tags=["inventario"])
def change_unit_state(
    unit_id: Id, data: UnitDisposition, actor: AdminActor, session: SessionDep
) -> PhysicalUnit:
    return catalogo.cambiar_estado(session, unit_id, data, actor)
