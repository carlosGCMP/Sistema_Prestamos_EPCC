"""Reportes de solo lectura: totales y cantidades agrupadas por estado."""

from datetime import datetime
from typing import Any

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.application.comun import ahora
from app.core.reglas import clasificar_reserva
from app.infrastructure.models import (
    Category,
    ItemType,
    Loan,
    LoanState,
    Person,
    PhysicalUnit,
    Reservation,
    ReservationState,
    Solicitante,
)


def contar_registros(sesion: Session, modelo: Any) -> int:
    """COUNT cuenta toda la tabla, no solo las filas cargadas por la interfaz."""
    return int(sesion.scalar(select(func.count()).select_from(modelo)) or 0)


def contar_por_estado(sesion: Session, modelo: Any) -> dict[str, int]:
    """GROUP BY reúne los registros que comparten el mismo estado."""
    consulta = select(modelo.state, func.count()).group_by(modelo.state).order_by(modelo.state)
    return {str(estado): cantidad for estado, cantidad in sesion.execute(consulta)}


def resumen(sesion: Session) -> dict[str, Any]:
    instante = ahora()
    estado_prestamo = case(
        (
            Loan.state.in_((LoanState.ACTIVE, LoanState.OVERDUE)),
            case((Loan.due_at < instante, "VENCIDO"), else_="ACTIVO"),
        ),
        else_=Loan.state,
    )
    prestamos: dict[str, int] = dict(
        sesion.execute(select(estado_prestamo, func.count()).group_by(estado_prestamo)).all()
    )
    prestamos.setdefault("ACTIVO", 0)
    prestamos.setdefault("VENCIDO", 0)
    fase_sql = case(
        (
            (Reservation.state == ReservationState.PENDING) & (Reservation.starts_at <= instante),
            "SIN_REVISION",
        ),
        (
            Reservation.state == ReservationState.CONFIRMED,
            case(
                (Reservation.ends_at <= instante, "SIN_ENTREGA"),
                (Reservation.starts_at <= instante, "EN_CURSO"),
                else_="POR_INICIAR",
            ),
        ),
        else_=Reservation.state,
    )
    fases: dict[str, int] = {}
    estados: dict[str, int] = {}
    for estado, fase, cantidad in sesion.execute(
        select(Reservation.state, fase_sql, func.count()).group_by(Reservation.state, fase_sql)
    ):
        estados[str(estado)] = estados.get(str(estado), 0) + cantidad
        fases[str(fase)] = fases.get(str(fase), 0) + cantidad
    return {
        "generado_en": instante,
        "personas": contar_registros(sesion, Person),
        "tipos": contar_registros(sesion, ItemType),
        "categorias": contar_registros(sesion, Category),
        "unidades": contar_registros(sesion, PhysicalUnit),
        "reservas": sum(estados.values()),
        "prestamos": sum(prestamos.values()),
        "inventario_por_estado": contar_por_estado(sesion, PhysicalUnit),
        "reservas_por_estado": estados,
        "prestamos_por_estado": prestamos,
        "reservas_por_fase": fases,
    }


def fase_reserva(reserva: Reservation, instante: datetime) -> str:
    return clasificar_reserva(reserva.state, reserva.starts_at, reserva.ends_at, instante)


def seguimiento(
    sesion: Session,
    persona_id: int | None,
    unidad_id: int | None,
    desde: datetime | None,
    hasta: datetime | None,
    limite: int,
    pagina: int,
) -> dict[str, Any]:
    """Sigue una persona o un ejemplar, con fechas de inicio y final exclusivo."""
    reservas = (
        select(Reservation, Person.full_name, PhysicalUnit.inventory_code)
        .join(Solicitante, Solicitante.id == Reservation.applicant_id)
        .join(Person, Person.id == Solicitante.person_id)
        .join(PhysicalUnit, PhysicalUnit.id == Reservation.unit_id)
    )
    prestamos = (
        select(Loan, Person.full_name, PhysicalUnit.inventory_code)
        .join(Solicitante, Solicitante.id == Loan.applicant_id)
        .join(Person, Person.id == Solicitante.person_id)
        .join(PhysicalUnit, PhysicalUnit.id == Loan.unit_id)
    )
    if persona_id is not None:
        reservas = reservas.where(Person.id == persona_id)
        prestamos = prestamos.where(Person.id == persona_id)
    if unidad_id is not None:
        reservas = reservas.where(PhysicalUnit.id == unidad_id)
        prestamos = prestamos.where(PhysicalUnit.id == unidad_id)
    if desde is not None:
        reservas = reservas.where(Reservation.starts_at >= desde)
        prestamos = prestamos.where(Loan.starts_at >= desde)
    if hasta is not None:
        reservas = reservas.where(Reservation.starts_at < hasta)
        prestamos = prestamos.where(Loan.starts_at < hasta)

    instante = ahora()
    offset = (pagina - 1) * limite
    return {
        "total_reservas": sesion.scalar(select(func.count()).select_from(reservas.subquery())),
        "total_prestamos": sesion.scalar(select(func.count()).select_from(prestamos.subquery())),
        "reservas": [
            {
                "id": str(r.id),
                "persona": nombre,
                "objeto": codigo,
                "desde": r.starts_at,
                "hasta": r.ends_at,
                "estado": fase_reserva(r, instante),
                "motivo": r.decision_reason,
            }
            for r, nombre, codigo in sesion.execute(
                reservas.order_by(Reservation.starts_at.desc(), Reservation.id.desc())
                .offset(offset)
                .limit(limite)
            )
        ],
        "prestamos": [
            {
                "id": str(p.id),
                "persona": nombre,
                "objeto": codigo,
                "desde": p.starts_at,
                "hasta": p.due_at,
                "estado": "VENCIDO"
                if p.state in (LoanState.ACTIVE, LoanState.OVERDUE) and p.due_at < instante
                else p.state.value,
                "devuelto": p.returned_at,
            }
            for p, nombre, codigo in sesion.execute(
                prestamos.order_by(Loan.starts_at.desc(), Loan.id.desc())
                .offset(offset)
                .limit(limite)
            )
        ],
    }
