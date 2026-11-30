"""Solicitud, decisión y cancelación de reservas."""

from fastapi import APIRouter, Query
from sqlalchemy import select
from sqlalchemy.orm import joinedload

from app.application.comun import ahora
from app.application.politicas import politica_anticipacion
from app.application.reservas import cancel_reservation, create_reservation, decide_reservation
from app.application.schemas import (
    Id,
    ReservationCreate,
    ReservationDecision,
    ReservationOut,
    ReservationTiming,
)
from app.core.reglas import MINUTOS_MINIMOS_RESERVA
from app.core.security import AdminActor, MemberActor, SessionDep
from app.infrastructure.models import ItemCard, PhysicalUnit, Reservation, Solicitante

router = APIRouter()


@router.post("/reservations", response_model=ReservationOut, status_code=201, tags=["reservas"])
def request_reservation(
    data: ReservationCreate, actor: MemberActor, session: SessionDep
) -> Reservation:
    return create_reservation(
        session, actor, data.unit_id, data.starts_at, data.ends_at, data.intended_use
    )


@router.get("/reservations/timing", tags=["reservas"])
def reservation_timing(_actor: MemberActor) -> ReservationTiming:
    minutos, minimo = politica_anticipacion(ahora())
    return ReservationTiming(
        min_advance_minutes=minutos,
        min_duration_minutes=MINUTOS_MINIMOS_RESERVA,
        earliest_start=minimo,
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
