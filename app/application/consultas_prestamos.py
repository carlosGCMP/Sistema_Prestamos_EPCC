"""Listados y totales de préstamos sujetos al alcance de la cuenta."""

from typing import Literal

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from app.application import prestamos
from app.application.comun import ahora
from app.application.schemas import LoanOut, LoanOverview
from app.infrastructure.models import Loan, LoanState, Person

FiltroPrestamo = Literal["ABIERTOS", "VENCIDO", "DEVUELTO"]


def _prestamos_visibles(actor: Person) -> Select[Loan]:
    consulta = select(Loan)
    if actor.is_admin:
        return consulta
    return consulta.where(Loan.applicant_id == (actor.applicant.id if actor.applicant else None))


def listar_prestamos(
    actor: Person,
    sesion: Session,
    limit: int = 100,
    loan_id: int | None = None,
) -> list[LoanOut]:
    consulta = _prestamos_visibles(actor)
    if loan_id is not None:
        consulta = consulta.where(Loan.id == loan_id)
    return [
        prestamos.salida_prestamo(sesion, fila)
        for fila in sesion.scalars(consulta.order_by(Loan.created_at.desc()).limit(limit))
    ]


def vista_prestamos(
    actor: Person,
    sesion: Session,
    filter_by: FiltroPrestamo | None = None,
    page: int = 1,
    limit: int = 25,
) -> LoanOverview:
    consulta = _prestamos_visibles(actor)
    instante = ahora()
    abiertos = consulta.where(Loan.state.in_((LoanState.ACTIVE, LoanState.OVERDUE)))
    vencidos = abiertos.where(Loan.due_at < instante)
    cantidad_abierta = sesion.scalar(select(func.count()).select_from(abiertos.subquery())) or 0
    cantidad_vencida = sesion.scalar(select(func.count()).select_from(vencidos.subquery())) or 0
    if filter_by == "ABIERTOS":
        filtrada, total = abiertos, cantidad_abierta
    elif filter_by == "VENCIDO":
        filtrada, total = vencidos, cantidad_vencida
    else:
        filtrada = consulta.where(Loan.state == LoanState.RETURNED) if filter_by else consulta
        total = sesion.scalar(select(func.count()).select_from(filtrada.subquery())) or 0
    if filter_by in ("ABIERTOS", "VENCIDO"):
        filtrada = filtrada.order_by(Loan.due_at, Loan.id)
    else:
        filtrada = filtrada.order_by(Loan.created_at.desc(), Loan.id.desc())
    filas = sesion.scalars(filtrada.offset((page - 1) * limit).limit(limit))
    return LoanOverview(
        loans=[prestamos.salida_prestamo(sesion, fila, instante=instante) for fila in filas],
        total=total,
        open_count=cantidad_abierta,
        overdue_count=cantidad_vencida,
    )
