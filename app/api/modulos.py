"""Rutas de políticas, préstamos y vinculación académica."""

from datetime import datetime
from typing import Any

from fastapi import APIRouter, Query
from sqlalchemy import select

from app.application import academico, politicas, prestamos
from app.application.comun import UseCaseError, ahora, instante_utc
from app.application.schemas import Id, LoanCreate, LoanOut, PolicyCreate, PolicyOut, ReturnCreate
from app.application.schemas_academicos import (
    MatriculaCrear,
    MatriculaSalida,
    PeriodoCrear,
    PeriodoSalida,
    RegistroAcademicoCrear,
    RegistroAcademicoSalida,
)
from app.core.security import AdminActor, MemberActor, SessionDep
from app.infrastructure.modelos_sql import (
    MatriculaRealizada,
    SemestreAcademico,
    VersionDeLaPolitica,
)
from app.infrastructure.models import AcademicRecord, Loan, LoanPolicy, Person, Role, Solicitante

router = APIRouter()


@router.get("/policies", response_model=list[PolicyOut], tags=["políticas"])
def listar_politicas(
    _actor: MemberActor,
    sesion: SessionDep,
    role: Role | None = None,
    item_type_id: Id | None = None,
    current: bool = False,
) -> list[PolicyOut]:
    consulta = select(LoanPolicy)
    if role is not None:
        consulta = consulta.where(LoanPolicy.role == role)
    if item_type_id is not None:
        consulta = consulta.where(LoanPolicy.item_type_id == item_type_id)
    if current:
        instante = ahora()
        consulta = consulta.where(
            LoanPolicy.active.is_(True),
            LoanPolicy.valid_from <= instante,
            LoanPolicy.valid_until.is_(None) | (LoanPolicy.valid_until > instante),
        )
    filas = sesion.scalars(
        consulta.order_by(LoanPolicy.item_type_id, LoanPolicy.role, LoanPolicy.version)
    )
    return [politicas.salida_politica(sesion, fila) for fila in filas]


@router.get("/policies/applicable", tags=["políticas"])
def politica_aplicable(
    item_type_id: Id,
    actor: MemberActor,
    sesion: SessionDep,
    person_id: Id | None = None,
    starts_at: datetime | None = None,
) -> dict[str, Any]:
    persona = actor
    if person_id is not None and person_id != actor.id:
        if not actor.is_admin:
            raise UseCaseError(403, "Solo puedes consultar tu política")
        objetivo = sesion.get(Person, person_id)
        if objetivo is None:
            raise UseCaseError(404, "Persona no encontrada")
        persona = objetivo
    politicas.validar_acceso(persona)
    instante = instante_utc(starts_at, "Fecha") if starts_at else ahora()
    return politicas.buscar_politica_vigente(sesion, persona.role, item_type_id, instante)


@router.post("/policies", response_model=PolicyOut, status_code=201, tags=["políticas"])
def publicar_politica(datos: PolicyCreate, actor: AdminActor, sesion: SessionDep) -> PolicyOut:
    return politicas.salida_politica(sesion, politicas.publicar_politica(sesion, datos, actor))


@router.get("/policies/{identificador}/history", tags=["políticas"])
def historial_politica(identificador: Id, _actor: AdminActor, sesion: SessionDep) -> list[str]:
    if sesion.get(LoanPolicy, identificador) is None:
        raise UseCaseError(404, "Política no encontrada")
    return list(
        sesion.scalars(
            select(VersionDeLaPolitica.contenido)
            .where(
                VersionDeLaPolitica.id_politica == identificador,
            )
            .order_by(VersionDeLaPolitica.id_version)
        )
    )


@router.get("/loans", response_model=list[LoanOut], tags=["préstamos"])
def listar_prestamos(
    actor: MemberActor,
    sesion: SessionDep,
    limit: int = Query(default=100, ge=1, le=500),
    loan_id: Id | None = None,
) -> list[LoanOut]:
    consulta = select(Loan)
    if loan_id is not None:
        consulta = consulta.where(Loan.id == loan_id)
    if not actor.is_admin:
        if actor.applicant is None:
            return []
        consulta = consulta.where(Loan.applicant_id == actor.applicant.id)
    return [
        prestamos.salida_prestamo(sesion, fila)
        for fila in sesion.scalars(consulta.order_by(Loan.created_at.desc()).limit(limit))
    ]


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


@router.get(
    "/academic/students", response_model=list[dict[str, str | None]], tags=["vinculación académica"]
)
def listar_estudiantes(_actor: AdminActor, sesion: SessionDep) -> list[dict[str, str | None]]:
    return [
        {"id": str(persona.id), "name": persona.full_name, "cui": persona.cui}
        for persona in sesion.scalars(
            select(Person).where(Person.role == Role.STUDENT).order_by(Person.full_name)
        )
    ]


@router.get("/academic/terms", response_model=list[PeriodoSalida], tags=["vinculación académica"])
def listar_periodos(_actor: AdminActor, sesion: SessionDep) -> list[SemestreAcademico]:
    return list(
        sesion.scalars(select(SemestreAcademico).order_by(SemestreAcademico.fecha_inicio.desc()))
    )


@router.post(
    "/academic/terms", response_model=PeriodoSalida, status_code=201, tags=["vinculación académica"]
)
def crear_periodo(datos: PeriodoCrear, actor: AdminActor, sesion: SessionDep) -> SemestreAcademico:
    return academico.crear_periodo(sesion, datos, actor)


@router.get(
    "/academic/records",
    response_model=list[RegistroAcademicoSalida],
    tags=["vinculación académica"],
)
def listar_registros(
    _actor: AdminActor, sesion: SessionDep, person_id: Id | None = None
) -> list[RegistroAcademicoSalida]:
    consulta = select(AcademicRecord)
    if person_id is not None:
        consulta = consulta.where(AcademicRecord.person_id == person_id)
    return [academico.salida_registro(sesion, fila) for fila in sesion.scalars(consulta)]


@router.post(
    "/academic/records", response_model=RegistroAcademicoSalida, tags=["vinculación académica"]
)
def guardar_registro(
    datos: RegistroAcademicoCrear, actor: AdminActor, sesion: SessionDep
) -> RegistroAcademicoSalida:
    return academico.salida_registro(sesion, academico.guardar_registro(sesion, datos, actor))


@router.get(
    "/academic/enrollments", response_model=list[MatriculaSalida], tags=["vinculación académica"]
)
def listar_matriculas(
    _actor: AdminActor, sesion: SessionDep, person_id: Id | None = None
) -> list[MatriculaSalida]:
    consulta = select(MatriculaRealizada)
    if person_id is not None:
        consulta = consulta.join(
            Solicitante, Solicitante.id == MatriculaRealizada.id_solicitante
        ).where(Solicitante.person_id == person_id)
    return [
        academico.salida_matricula(sesion, fila)
        for fila in sesion.scalars(consulta.order_by(MatriculaRealizada.fecha_matricula.desc()))
    ]


@router.post(
    "/academic/enrollments",
    response_model=MatriculaSalida,
    status_code=201,
    tags=["vinculación académica"],
)
def registrar_matricula(
    datos: MatriculaCrear, actor: AdminActor, sesion: SessionDep
) -> MatriculaSalida:
    return academico.salida_matricula(sesion, academico.registrar_matricula(sesion, datos, actor))
