"""Vinculación académica y matrículas."""

from fastapi import APIRouter
from sqlalchemy import select

from app.application import academico
from app.application.schemas import Id
from app.application.schemas_academicos import (
    MatriculaCrear,
    MatriculaSalida,
    PeriodoCrear,
    PeriodoSalida,
    RegistroAcademicoCrear,
    RegistroAcademicoSalida,
)
from app.core.security import AdminActor, SessionDep
from app.infrastructure.modelos_sql import MatriculaRealizada, SemestreAcademico
from app.infrastructure.models import AcademicRecord, Person, Role, Solicitante

router = APIRouter()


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
