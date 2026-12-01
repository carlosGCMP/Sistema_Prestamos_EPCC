"""Vinculación académica y matrículas."""

from fastapi import APIRouter
from sqlalchemy import select

from app.application import academico
from app.application.esquemas import Identificador
from app.application.esquemas_academicos import (
    MatriculaCrear,
    MatriculaSalida,
    PeriodoCrear,
    PeriodoSalida,
    RegistroAcademicoCrear,
    RegistroAcademicoSalida,
)
from app.core.seguridad import ActorAdministrador, SesionPeticion
from app.infrastructure.modelos import InformacionAcademica, Persona, Rol, Solicitante
from app.infrastructure.modelos_sql import MatriculaRealizada, SemestreAcademico

router = APIRouter()


@router.get(
    "/academic/students", response_model=list[dict[str, str | None]], tags=["vinculación académica"]
)
def listar_estudiantes(
    _actor: ActorAdministrador, sesion: SesionPeticion
) -> list[dict[str, str | None]]:
    return [
        {"id": str(persona.id), "name": persona.nombre_completo, "cui": persona.cui}
        for persona in sesion.scalars(
            select(Persona).where(Persona.rol == Rol.ESTUDIANTE).order_by(Persona.nombre_completo)
        )
    ]


@router.get("/academic/terms", response_model=list[PeriodoSalida], tags=["vinculación académica"])
def listar_periodos(_actor: ActorAdministrador, sesion: SesionPeticion) -> list[SemestreAcademico]:
    return list(
        sesion.scalars(select(SemestreAcademico).order_by(SemestreAcademico.fecha_inicio.desc()))
    )


@router.post(
    "/academic/terms", response_model=PeriodoSalida, status_code=201, tags=["vinculación académica"]
)
def crear_periodo(
    datos: PeriodoCrear, actor: ActorAdministrador, sesion: SesionPeticion
) -> SemestreAcademico:
    return academico.crear_periodo(sesion, datos, actor)


@router.get(
    "/academic/records",
    response_model=list[RegistroAcademicoSalida],
    tags=["vinculación académica"],
)
def listar_registros(
    _actor: ActorAdministrador, sesion: SesionPeticion, person_id: Identificador | None = None
) -> list[RegistroAcademicoSalida]:
    consulta = select(InformacionAcademica)
    if person_id is not None:
        consulta = consulta.where(InformacionAcademica.persona_id == person_id)
    return [academico.salida_registro(sesion, fila) for fila in sesion.scalars(consulta)]


@router.post(
    "/academic/records", response_model=RegistroAcademicoSalida, tags=["vinculación académica"]
)
def guardar_registro(
    datos: RegistroAcademicoCrear, actor: ActorAdministrador, sesion: SesionPeticion
) -> RegistroAcademicoSalida:
    return academico.salida_registro(sesion, academico.guardar_registro(sesion, datos, actor))


@router.get(
    "/academic/enrollments", response_model=list[MatriculaSalida], tags=["vinculación académica"]
)
def listar_matriculas(
    _actor: ActorAdministrador, sesion: SesionPeticion, person_id: Identificador | None = None
) -> list[MatriculaSalida]:
    consulta = select(MatriculaRealizada)
    if person_id is not None:
        consulta = consulta.join(
            Solicitante, Solicitante.id == MatriculaRealizada.id_solicitante
        ).where(Solicitante.persona_id == person_id)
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
    datos: MatriculaCrear, actor: ActorAdministrador, sesion: SesionPeticion
) -> MatriculaSalida:
    return academico.salida_matricula(sesion, academico.registrar_matricula(sesion, datos, actor))
