"""Consulta, entrega y devolución de préstamos."""

from fastapi import APIRouter, Query

from app.application import consultas_prestamos, prestamos
from app.application.consultas_prestamos import FiltroPrestamo
from app.application.schemas import Id, LoanCreate, LoanOut, LoanOverview, ReturnCreate
from app.core.security import AdminActor, MemberActor, SessionDep

router = APIRouter()


@router.get("/loans", response_model=list[LoanOut], tags=["préstamos"])
def listar_prestamos(
    actor: MemberActor,
    sesion: SessionDep,
    limit: int = Query(default=100, ge=1, le=500),
    loan_id: Id | None = None,
) -> list[LoanOut]:
    return consultas_prestamos.listar_prestamos(actor, sesion, limit, loan_id)


@router.get("/loans/overview", tags=["préstamos"])
def vista_prestamos(
    actor: MemberActor,
    sesion: SessionDep,
    filter_by: FiltroPrestamo | None = None,
    page: int = Query(default=1, ge=1, le=100_000),
    limit: int = Query(default=25, ge=1, le=100),
) -> LoanOverview:
    return consultas_prestamos.vista_prestamos(actor, sesion, filter_by, page, limit)


@router.post("/loans", response_model=LoanOut, status_code=201, tags=["préstamos"])
def entregar_prestamo(datos: LoanCreate, actor: AdminActor, sesion: SessionDep) -> LoanOut:
    return prestamos.salida_prestamo(sesion, prestamos.entregar(sesion, datos, actor))


@router.post("/loans/{identificador}/return", response_model=LoanOut, tags=["préstamos"])
def devolver_prestamo(
    identificador: Id, datos: ReturnCreate, actor: AdminActor, sesion: SessionDep
) -> LoanOut:
    return prestamos.salida_prestamo(
        sesion, prestamos.devolver(sesion, identificador, datos, actor)
    )
