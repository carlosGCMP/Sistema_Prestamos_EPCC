"""Registro manual de períodos, información académica y matrículas; no consulta a la UNSA."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.application.comun import ErrorCasoUso, ahora, registrar_auditoria
from app.application.esquemas_academicos import (
    MatriculaCrear,
    MatriculaSalida,
    PeriodoCrear,
    RegistroAcademicoCrear,
    RegistroAcademicoSalida,
)
from app.infrastructure.modelos import InformacionAcademica, PerfilEstudiante, Persona, Rol
from app.infrastructure.modelos_sql import MatriculaRealizada, SemestreAcademico


def obtener_estudiante(sesion: Session, persona_id: int, *, bloquear: bool = False) -> Persona:
    consulta = select(Persona).where(Persona.id == persona_id)
    if bloquear:
        consulta = consulta.with_for_update()
    persona = sesion.scalar(consulta)
    if persona is None:
        raise ErrorCasoUso(404, "Persona no encontrada")
    if (
        persona.rol != Rol.ESTUDIANTE
        or persona.perfil_estudiante is None
        or persona.solicitante is None
    ):
        raise ErrorCasoUso(422, "La persona debe tener un perfil de estudiante")
    return persona


def crear_periodo(sesion: Session, datos: PeriodoCrear, actor: Persona) -> SemestreAcademico:
    periodo = SemestreAcademico(**datos.model_dump())
    sesion.add(periodo)
    sesion.flush()
    registrar_auditoria(sesion, actor, "PERIODO_CREADO", "SemestreAcademico", periodo.id_semestre)
    return periodo


def guardar_registro(
    sesion: Session, datos: RegistroAcademicoCrear, actor: Persona
) -> InformacionAcademica:
    persona = obtener_estudiante(sesion, datos.persona_id, bloquear=True)
    assert persona.solicitante is not None
    periodo = sesion.scalar(
        select(SemestreAcademico).where(SemestreAcademico.nombre_semestre == datos.periodo)
    )
    if periodo is None:
        raise ErrorCasoUso(422, "Selecciona un período académico registrado")
    registro = sesion.scalar(
        select(InformacionAcademica).where(InformacionAcademica.persona_id == persona.id)
    )
    if registro is None:
        registro = InformacionAcademica(
            persona_id=persona.id, solicitante_id=persona.solicitante.id
        )
        sesion.add(registro)
    elif registro.periodo != periodo.nombre_semestre:
        inicio_guardado = sesion.scalar(
            select(SemestreAcademico.fecha_inicio).where(
                SemestreAcademico.nombre_semestre == registro.periodo
            )
        )
        if inicio_guardado is not None and periodo.fecha_inicio < inicio_guardado:
            raise ErrorCasoUso(
                409, f"La situación actual corresponde al período {registro.periodo}"
            )
    registro.situacion = datos.situacion
    registro.periodo = datos.periodo
    campos = datos.model_fields_set
    if "promedio_acumulado" in campos:
        registro.promedio = datos.promedio_acumulado
    if "creditos_aprobados" in campos:
        registro.creditos_aprobados = datos.creditos_aprobados
    if "creditos_reprobados" in campos:
        registro.creditos_reprobados = datos.creditos_reprobados
    if "creditos_cursando" in campos:
        registro.creditos_cursando = datos.creditos_cursando
    registro.fecha_verificacion = ahora()
    registrar_auditoria(
        sesion, actor, "REGISTRO_ACADEMICO_GUARDADO", "InformacionEstudiante", persona.id
    )
    return registro


def salida_registro(sesion: Session, registro: InformacionAcademica) -> RegistroAcademicoSalida:
    persona = sesion.get(Persona, registro.persona_id)
    assert persona is not None
    return RegistroAcademicoSalida.model_validate(
        {
            "id": registro.id,
            "persona_id": persona.id,
            "estudiante": persona.nombre_completo,
            "cui": persona.cui,
            "situacion": registro.situacion,
            "periodo": registro.periodo,
            "promedio_acumulado": registro.promedio,
            "creditos_aprobados": registro.creditos_aprobados,
            "creditos_reprobados": registro.creditos_reprobados,
            "creditos_cursando": registro.creditos_cursando,
            "fecha_verificacion": registro.fecha_verificacion,
        }
    )


def registrar_matricula(
    sesion: Session, datos: MatriculaCrear, actor: Persona
) -> MatriculaRealizada:
    persona = obtener_estudiante(sesion, datos.persona_id, bloquear=True)
    assert persona.solicitante is not None
    if sesion.get(SemestreAcademico, datos.id_semestre) is None:
        raise ErrorCasoUso(404, "Período académico no encontrado")
    if (
        sesion.scalar(
            select(MatriculaRealizada.id_matricula).where(
                MatriculaRealizada.id_solicitante == persona.solicitante.id,
                MatriculaRealizada.id_semestre == datos.id_semestre,
            )
        )
        is not None
    ):
        raise ErrorCasoUso(409, "El estudiante ya tiene matrícula en ese período")
    matricula = MatriculaRealizada(
        id_solicitante=persona.solicitante.id, id_semestre=datos.id_semestre
    )
    sesion.add(matricula)
    sesion.flush()
    registrar_auditoria(
        sesion, actor, "MATRICULA_REGISTRADA", "MatriculaRealizada", matricula.id_matricula
    )
    return matricula


def salida_matricula(sesion: Session, matricula: MatriculaRealizada) -> MatriculaSalida:
    perfil = sesion.get(PerfilEstudiante, matricula.id_solicitante)
    assert perfil is not None
    persona = sesion.get(Persona, perfil.persona_id)
    periodo = sesion.get(SemestreAcademico, matricula.id_semestre)
    assert persona is not None and periodo is not None
    return MatriculaSalida(
        id_matricula=matricula.id_matricula,
        persona_id=persona.id,
        estudiante=persona.nombre_completo,
        cui=persona.cui,
        id_semestre=periodo.id_semestre,
        nombre_semestre=periodo.nombre_semestre,
        fecha_matricula=matricula.fecha_matricula,
    )
