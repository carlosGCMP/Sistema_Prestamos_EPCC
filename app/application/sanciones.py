"""Sanciones manuales vinculadas a préstamos y derecho a una apelación."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.application.comun import UseCaseError, audit
from app.application.schemas import Id
from app.infrastructure.modelos_sql import (
    ApelacionDeSancion,
    CumplimientoDeSancion,
    EstadoDeLaSancion,
    Sancion,
    TipoDeSancion,
)
from app.infrastructure.models import AuditEvent, Loan, Person, PhysicalUnit, Solicitante


class Motivo(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    motivo: str = Field(min_length=5, max_length=1000)


class AltaSancion(Motivo):
    prestamo_id: Id
    tipo: Literal["ADVERTENCIA", "BLOQUEO_RESERVAS"]


class DecisionSancion(Motivo):
    accion: Literal["ratificar", "anular", "cumplir"]


def _estado(sesion: Session, nombre: str) -> int:
    valor = sesion.scalar(
        select(EstadoDeLaSancion.id_estado).where(EstadoDeLaSancion.nombre_estado == nombre)
    )
    if valor is None:
        raise UseCaseError(500, "Falta inicializar el catálogo de sanciones")
    return valor


def tiene_bloqueo(sesion: Session, solicitante_id: int) -> bool:
    return (
        sesion.scalar(
            select(Sancion.id_sancion)
            .join(Loan, Loan.id == Sancion.id_prestamo)
            .join(EstadoDeLaSancion)
            .join(TipoDeSancion)
            .where(
                Loan.applicant_id == solicitante_id,
                EstadoDeLaSancion.nombre_estado == "ACTIVA",
                TipoDeSancion.nombre_tipo_sancion == "BLOQUEO_RESERVAS",
            )
            .limit(1)
        )
        is not None
    )


def listar(sesion: Session, actor: Person, prestamo_id: int | None) -> list[dict[str, object]]:
    consulta = (
        select(
            Sancion,
            Loan,
            Person,
            PhysicalUnit,
            TipoDeSancion,
            EstadoDeLaSancion,
            ApelacionDeSancion,
            CumplimientoDeSancion,
        )
        .join(Loan, Loan.id == Sancion.id_prestamo)
        .join(Solicitante, Solicitante.id == Loan.applicant_id)
        .join(Person, Person.id == Solicitante.person_id)
        .join(PhysicalUnit, PhysicalUnit.id == Loan.unit_id)
        .join(TipoDeSancion, TipoDeSancion.id_tipo_sancion == Sancion.id_tipo_sancion)
        .join(EstadoDeLaSancion, EstadoDeLaSancion.id_estado == Sancion.id_estado)
        .outerjoin(ApelacionDeSancion)
        .outerjoin(CumplimientoDeSancion)
        .order_by(Sancion.id_sancion.desc())
        .limit(200)
    )
    if not actor.is_admin:
        consulta = consulta.where(Person.id == actor.id)
    if prestamo_id is not None:
        consulta = consulta.where(Loan.id == prestamo_id)
    filas = sesion.execute(consulta).all()
    decisiones: dict[str, object] = {}
    ids = [str(fila[0].id_sancion) for fila in filas]
    if ids:
        for evento in sesion.scalars(
            select(AuditEvent)
            .where(
                AuditEvent.entity_type == "Sancion",
                AuditEvent.entity_id.in_(ids),
                AuditEvent.action == "SANCION_RESUELTA",
            )
            .order_by(AuditEvent.id.desc())
        ):
            decisiones.setdefault(evento.entity_id, evento.details.get("motivo"))
    return [
        {
            "id": str(s.id_sancion),
            "prestamo_id": str(p.id),
            "persona": persona.full_name,
            "objeto": u.inventory_code,
            "tipo": tipo.nombre_tipo_sancion,
            "estado": estado.nombre_estado,
            "motivo": s.descripcion,
            "fecha": s.fecha_sancion,
            "apelacion": apelacion.descripcion if apelacion else None,
            "cumplimiento": cumplimiento.descripcion if cumplimiento else None,
            "decision": decisiones.get(str(s.id_sancion)),
            "puede_resolver": actor.is_admin and persona.id != actor.id,
            "puede_apelar": persona.id == actor.id
            and estado.nombre_estado == "ACTIVA"
            and apelacion is None,
        }
        for s, p, persona, u, tipo, estado, apelacion, cumplimiento in filas
    ]


def registrar(sesion: Session, datos: AltaSancion, actor: Person) -> int:
    referencia = sesion.get(Loan, datos.prestamo_id)
    if referencia is None:
        raise UseCaseError(404, "Préstamo no encontrado")
    _bloquear_titular(sesion, referencia.applicant_id)
    prestamo = sesion.scalar(select(Loan).where(Loan.id == datos.prestamo_id).with_for_update())
    if prestamo is None:
        raise UseCaseError(404, "Préstamo no encontrado")
    solicitante = sesion.get(Solicitante, prestamo.applicant_id)
    if solicitante and solicitante.person_id == actor.id:
        raise UseCaseError(403, "Otro administrador debe registrar una sanción sobre tu préstamo")
    tipo = sesion.scalar(
        select(TipoDeSancion).where(TipoDeSancion.nombre_tipo_sancion == datos.tipo)
    )
    if tipo is None:
        raise UseCaseError(500, "Falta inicializar el tipo de sanción")
    if (
        sesion.scalar(
            select(Sancion.id_sancion)
            .join(EstadoDeLaSancion)
            .where(
                Sancion.id_prestamo == prestamo.id,
                Sancion.id_tipo_sancion == tipo.id_tipo_sancion,
                EstadoDeLaSancion.nombre_estado.in_(("ACTIVA", "APELADA")),
            )
            .limit(1)
        )
        is not None
    ):
        raise UseCaseError(409, "Ya existe una sanción abierta de este tipo para el préstamo")
    sancion = Sancion(
        id_prestamo=prestamo.id,
        id_tipo_sancion=tipo.id_tipo_sancion,
        id_estado=_estado(sesion, "ACTIVA"),
        descripcion=datos.motivo,
    )
    sesion.add(sancion)
    sesion.flush()
    audit(
        sesion,
        actor,
        "SANCION_REGISTRADA",
        "Sancion",
        sancion.id_sancion,
        {"tipo": datos.tipo, "motivo": datos.motivo},
    )
    return sancion.id_sancion


def _bloquear_titular(sesion: Session, solicitante_id: int) -> None:
    sesion.scalar(
        select(Person.id)
        .join(Solicitante, Solicitante.person_id == Person.id)
        .where(Solicitante.id == solicitante_id)
        .with_for_update(of=Person)
    )


def _bloquear(sesion: Session, identificador: int) -> tuple[Sancion, int, str]:
    titular = sesion.execute(
        select(Loan.applicant_id, Solicitante.person_id)
        .join(Sancion, Sancion.id_prestamo == Loan.id)
        .join(Solicitante, Solicitante.id == Loan.applicant_id)
        .where(Sancion.id_sancion == identificador)
    ).one_or_none()
    if titular is None:
        raise UseCaseError(404, "Sanción no encontrada")
    _bloquear_titular(sesion, titular.applicant_id)
    sancion = sesion.scalar(
        select(Sancion).where(Sancion.id_sancion == identificador).with_for_update()
    )
    if sancion is None:
        raise UseCaseError(404, "Sanción no encontrada")
    estado = sesion.get(EstadoDeLaSancion, sancion.id_estado)
    assert estado is not None  # Existe una clave foránea para el estado.
    return sancion, titular.person_id, estado.nombre_estado


def apelar(sesion: Session, identificador: int, datos: Motivo, actor: Person) -> None:
    sancion, titular, estado = _bloquear(sesion, identificador)
    if titular != actor.id:
        raise UseCaseError(404, "Sanción no encontrada")
    if (
        estado != "ACTIVA"
        or sesion.scalar(
            select(ApelacionDeSancion.id_apelacion).where(
                ApelacionDeSancion.id_sancion == sancion.id_sancion
            )
        )
        is not None
    ):
        raise UseCaseError(409, "La sanción ya fue apelada o no está activa")
    sesion.add(ApelacionDeSancion(id_sancion=sancion.id_sancion, descripcion=datos.motivo))
    sancion.id_estado = _estado(sesion, "APELADA")
    audit(sesion, actor, "SANCION_APELADA", "Sancion", identificador, {"motivo": datos.motivo})


def resolver(sesion: Session, identificador: int, datos: DecisionSancion, actor: Person) -> None:
    sancion, titular, estado = _bloquear(sesion, identificador)
    if titular == actor.id:
        raise UseCaseError(403, "Otro administrador debe resolver esta sanción")
    transiciones = {
        "ratificar": ({"APELADA"}, "ACTIVA"),
        "anular": ({"ACTIVA", "APELADA"}, "ANULADA"),
        "cumplir": ({"ACTIVA"}, "CUMPLIDA"),
    }
    previos, destino = transiciones[datos.accion]
    if estado not in previos:
        raise UseCaseError(409, "La acción no está disponible para el estado actual")
    if destino == "CUMPLIDA":
        sesion.add(CumplimientoDeSancion(id_sancion=identificador, descripcion=datos.motivo))
    sancion.id_estado = _estado(sesion, destino)
    audit(
        sesion,
        actor,
        "SANCION_RESUELTA",
        "Sancion",
        identificador,
        {"accion": datos.accion, "estado": destino, "motivo": datos.motivo},
    )
