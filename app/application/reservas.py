"""Solicitud, decisión y cancelación de reservas."""

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.application.comun import UseCaseError, ahora, audit
from app.application.comun import instante_utc as _aware_utc
from app.application.politicas import validar_acceso, validar_intervalo_solicitud, validar_reserva
from app.application.sanciones import tiene_bloqueo
from app.infrastructure.modelos_sql import RegistroDeReserva
from app.infrastructure.models import (
    Person,
    PersonState,
    PhysicalUnit,
    Reservation,
    ReservationState,
    Solicitante,
    UnitState,
)


def create_reservation(
    session: Session,
    applicant: Person,
    unit_id: int,
    starts_at: datetime,
    ends_at: datetime,
    intended_use: str,
) -> Reservation:
    validar_acceso(applicant)
    starts_at, ends_at = validar_intervalo_solicitud(applicant.role, starts_at, ends_at, ahora())
    assert applicant.applicant is not None
    applicant = _active_person(session, applicant.applicant.id)
    assert applicant.applicant is not None
    if tiene_bloqueo(session, applicant.applicant.id):
        raise UseCaseError(403, "Tienes un bloqueo de reservas activo. Consulta Mis sanciones.")
    unit = session.get(PhysicalUnit, unit_id)
    if unit is None:
        raise UseCaseError(404, "Unidad física no encontrada")
    # Rol, cuenta, disponibilidad, cruces, cupo y política: validar_reserva los
    # comprueba en un solo lugar (app/application/politicas.py).
    politica = validar_reserva(session, applicant, unit, starts_at, ends_at)

    reservation = Reservation(
        applicant_id=applicant.applicant.id,
        unit_id=unit.id,
        starts_at=starts_at,
        ends_at=ends_at,
        intended_use=intended_use,
    )
    session.add(reservation)
    session.flush()
    audit(
        session,
        applicant,
        "RESERVA_SOLICITADA",
        "SolicitudDeReserva",
        reservation.id,
        {"politica": politica},
    )
    return reservation


def _active_person(session: Session, applicant_id: int) -> Person:
    solicitante = session.get(Solicitante, applicant_id)
    if solicitante is None:
        raise UseCaseError(409, "Solicitante no encontrado")
    person = session.scalar(
        select(Person)
        .where(Person.id == solicitante.person_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if person is None or person.state != PersonState.ACTIVE:
        raise UseCaseError(409, "La persona solicitante no está activa")
    return person


def _active_unit(session: Session, unit_id: int) -> PhysicalUnit:
    unit = session.scalar(
        select(PhysicalUnit)
        .where(PhysicalUnit.id == unit_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if unit is None:
        raise UseCaseError(404, "Unidad física no encontrada")
    if unit.state != UnitState.AVAILABLE:
        raise UseCaseError(409, "La unidad no está disponible")
    return unit


def decide_reservation(
    session: Session,
    reservation_id: int,
    administrator: Person,
    confirm: bool,
    reason: str | None,
) -> Reservation:
    existing = session.get(Reservation, reservation_id)
    if existing is None:
        raise UseCaseError(404, "Reserva no encontrada")

    applicant: Person | None = None
    unit: PhysicalUnit | None = None
    if confirm:
        if administrator.applicant and administrator.applicant.id == existing.applicant_id:
            raise UseCaseError(403, "Un administrador no puede confirmar su propia reserva")
        applicant = _active_person(session, existing.applicant_id)
        if applicant.account is None or not applicant.account.active:
            raise UseCaseError(409, "La persona solicitante no tiene cuenta activa")
        unit = _active_unit(session, existing.unit_id)

    reservation = session.scalar(
        select(Reservation)
        .where(Reservation.id == reservation_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if reservation is None:
        raise UseCaseError(404, "Reserva no encontrada")
    if reservation.state != ReservationState.PENDING:
        raise UseCaseError(409, "Solo se pueden decidir reservas pendientes")
    if not confirm and (not reason or not reason.strip()):
        raise UseCaseError(422, "El rechazo requiere un motivo")

    if confirm:
        assert unit is not None
        starts_at = _aware_utc(reservation.starts_at, "starts_at")
        ends_at = _aware_utc(reservation.ends_at, "ends_at")
        if starts_at <= ahora():
            raise UseCaseError(409, "La reserva debe confirmarse antes de su inicio")
        assert applicant is not None
        assert applicant.applicant is not None
        if tiene_bloqueo(session, applicant.applicant.id):
            raise UseCaseError(409, "El solicitante tiene un bloqueo de reservas activo")
        # Cruces, disponibilidad, cupo y política: validar_reserva los comprueba
        # en un solo lugar (app/application/politicas.py).
        politica = validar_reserva(
            session, applicant, unit, starts_at, ends_at, reserva_excluida=reservation.id
        )
        reservation.state = ReservationState.CONFIRMED
        session.add(
            RegistroDeReserva(
                id_solicitud=reservation.id,
                id_solicitante=reservation.applicant_id,
                id_unidad_fisica=reservation.unit_id,
                fecha_reserva=reservation.starts_at,
                fecha_expiracion=reservation.ends_at,
                estado=ReservationState.CONFIRMED.value,
            )
        )
    else:
        reservation.state = ReservationState.REJECTED
        reservation.decision_reason = reason

    audit(
        session,
        administrator,
        "RESERVA_CONFIRMADA" if confirm else "RESERVA_RECHAZADA",
        "SolicitudDeReserva",
        reservation.id,
        {"reason": reason, "politica": politica} if confirm else {"reason": reason},
    )
    return reservation


def cancel_reservation(
    session: Session, reservation_id: int, actor: Person, reason: str | None
) -> Reservation:
    reservation = session.scalar(
        select(Reservation)
        .where(Reservation.id == reservation_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if reservation is None:
        raise UseCaseError(404, "Reserva no encontrada")
    titular = actor.applicant is not None and reservation.applicant_id == actor.applicant.id
    if not titular and not actor.is_admin:
        raise UseCaseError(403, "Solo el titular o personal autorizado puede cancelar la reserva")
    if reservation.state not in (ReservationState.PENDING, ReservationState.CONFIRMED):
        raise UseCaseError(409, "La reserva ya no puede cancelarse")
    if actor.is_admin:
        if not reason or not reason.strip():
            raise UseCaseError(422, "El administrador debe indicar el motivo de cancelación")
    elif reservation.starts_at <= ahora():
        raise UseCaseError(409, "El solicitante solo puede cancelar antes del inicio")
    reservation.state = ReservationState.CANCELLED
    reservation.decision_reason = reason
    registro = session.scalar(
        select(RegistroDeReserva).where(RegistroDeReserva.id_solicitud == reservation.id)
    )
    if registro is not None:
        registro.estado = ReservationState.CANCELLED.value
    audit(session, actor, "RESERVA_CANCELADA", "SolicitudDeReserva", reservation.id)
    return reservation
