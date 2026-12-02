"""Sanciones manuales vinculadas a préstamos y derecho a una apelación."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.application.comun import ErrorCasoUso, registrar_auditoria
from app.application.esquemas import Identificador
from app.infrastructure.modelos import EventoAuditoria, Persona, Prestamo, Solicitante, UnidadFisica
from app.infrastructure.modelos_sql import (
    ApelacionDeSancion,
    CumplimientoDeSancion,
    EstadoDeLaSancion,
    Sancion,
    TipoDeSancion,
)


class Motivo(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    motivo: str = Field(min_length=5, max_length=1000)


class AltaSancion(Motivo):
    prestamo_id: Identificador
    tipo: Literal["ADVERTENCIA", "BLOQUEO_RESERVAS"]


class DecisionSancion(Motivo):
    accion: Literal["ratificar", "anular", "cumplir"]


def _estado(sesion: Session, nombre: str) -> int:
    valor = sesion.scalar(
        select(EstadoDeLaSancion.id_estado).where(EstadoDeLaSancion.nombre_estado == nombre)
    )
    if valor is None:
        raise ErrorCasoUso(500, "Falta inicializar el catálogo de sanciones")
    return valor


def tiene_bloqueo(sesion: Session, solicitante_id: int) -> bool:
    return (
        sesion.scalar(
            select(Sancion.id_sancion)
            .join(Prestamo, Prestamo.id == Sancion.id_prestamo)
            .join(EstadoDeLaSancion)
            .join(TipoDeSancion)
            .where(
                Prestamo.solicitante_id == solicitante_id,
                EstadoDeLaSancion.nombre_estado == "ACTIVA",
                TipoDeSancion.nombre_tipo_sancion == "BLOQUEO_RESERVAS",
            )
            .limit(1)
        )
        is not None
    )


def listar(
    sesion: Session,
    actor: Persona,
    prestamo_id: int | None,
    *,
    persona_id: int | None = None,
    limite: int,
    desplazamiento: int,
) -> list[dict[str, object]]:
    consulta = (
        select(
            Sancion,
            Prestamo,
            Persona,
            UnidadFisica,
            TipoDeSancion,
            EstadoDeLaSancion,
            ApelacionDeSancion,
            CumplimientoDeSancion,
        )
        .join(Prestamo, Prestamo.id == Sancion.id_prestamo)
        .join(Solicitante, Solicitante.id == Prestamo.solicitante_id)
        .join(Persona, Persona.id == Solicitante.persona_id)
        .join(UnidadFisica, UnidadFisica.id == Prestamo.unidad_id)
        .join(TipoDeSancion, TipoDeSancion.id_tipo_sancion == Sancion.id_tipo_sancion)
        .join(EstadoDeLaSancion, EstadoDeLaSancion.id_estado == Sancion.id_estado)
        .outerjoin(ApelacionDeSancion)
        .outerjoin(CumplimientoDeSancion)
    )
    if not actor.es_admin:
        if persona_id is not None and persona_id != actor.id:
            raise ErrorCasoUso(403, "Solo puedes consultar tu propio historial de sanciones")
        consulta = consulta.where(Persona.id == actor.id)
    elif persona_id is not None:
        consulta = consulta.where(Persona.id == persona_id)
    if prestamo_id is not None:
        consulta = consulta.where(Prestamo.id == prestamo_id)
    consulta = (
        consulta.order_by(Sancion.fecha_sancion.desc(), Sancion.id_sancion.desc())
        .offset(desplazamiento)
        .limit(limite)
    )
    filas = sesion.execute(consulta).all()
    decisiones: dict[str, object] = {}
    ids = [str(fila[0].id_sancion) for fila in filas]
    if ids:
        for evento in sesion.scalars(
            select(EventoAuditoria)
            .where(
                EventoAuditoria.tipo_entidad == "Sancion",
                EventoAuditoria.entidad_id.in_(ids),
                EventoAuditoria.accion == "SANCION_RESUELTA",
            )
            .order_by(EventoAuditoria.id.desc())
        ):
            decisiones.setdefault(evento.entidad_id, evento.detalles.get("motivo"))
    return [
        {
            "id": str(s.id_sancion),
            "prestamo_id": str(p.id),
            "persona": persona.nombre_completo,
            "objeto": u.codigo_inventario,
            "tipo": tipo.nombre_tipo_sancion,
            "estado": estado.nombre_estado,
            "motivo": s.descripcion,
            "fecha": s.fecha_sancion,
            "apelacion": apelacion.descripcion if apelacion else None,
            "cumplimiento": cumplimiento.descripcion if cumplimiento else None,
            "decision": decisiones.get(str(s.id_sancion)),
            "puede_resolver": actor.es_admin and persona.id != actor.id,
            "puede_apelar": persona.id == actor.id
            and estado.nombre_estado == "ACTIVA"
            and apelacion is None,
        }
        for s, p, persona, u, tipo, estado, apelacion, cumplimiento in filas
    ]


def registrar(sesion: Session, datos: AltaSancion, actor: Persona) -> int:
    referencia = sesion.get(Prestamo, datos.prestamo_id)
    if referencia is None:
        raise ErrorCasoUso(404, "Préstamo no encontrado")
    _bloquear_titular(sesion, referencia.solicitante_id)
    prestamo = sesion.scalar(
        select(Prestamo).where(Prestamo.id == datos.prestamo_id).with_for_update()
    )
    if prestamo is None:
        raise ErrorCasoUso(404, "Préstamo no encontrado")
    solicitante = sesion.get(Solicitante, prestamo.solicitante_id)
    if solicitante and solicitante.persona_id == actor.id:
        raise ErrorCasoUso(403, "Otro administrador debe registrar una sanción sobre tu préstamo")
    tipo = sesion.scalar(
        select(TipoDeSancion).where(TipoDeSancion.nombre_tipo_sancion == datos.tipo)
    )
    if tipo is None:
        raise ErrorCasoUso(500, "Falta inicializar el tipo de sanción")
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
        raise ErrorCasoUso(409, "Ya existe una sanción abierta de este tipo para el préstamo")
    sancion = Sancion(
        id_prestamo=prestamo.id,
        id_tipo_sancion=tipo.id_tipo_sancion,
        id_estado=_estado(sesion, "ACTIVA"),
        descripcion=datos.motivo,
    )
    sesion.add(sancion)
    sesion.flush()
    registrar_auditoria(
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
        select(Persona.id)
        .join(Solicitante, Solicitante.persona_id == Persona.id)
        .where(Solicitante.id == solicitante_id)
        .with_for_update(of=Persona)
    )


def _bloquear(sesion: Session, identificador: int) -> tuple[Sancion, int, str]:
    titular = sesion.execute(
        select(Prestamo.solicitante_id, Solicitante.persona_id)
        .join(Sancion, Sancion.id_prestamo == Prestamo.id)
        .join(Solicitante, Solicitante.id == Prestamo.solicitante_id)
        .where(Sancion.id_sancion == identificador)
    ).one_or_none()
    if titular is None:
        raise ErrorCasoUso(404, "Sanción no encontrada")
    _bloquear_titular(sesion, titular.solicitante_id)
    sancion = sesion.scalar(
        select(Sancion).where(Sancion.id_sancion == identificador).with_for_update()
    )
    if sancion is None:
        raise ErrorCasoUso(404, "Sanción no encontrada")
    estado = sesion.get(EstadoDeLaSancion, sancion.id_estado)
    assert estado is not None  # Existe una clave foránea para el estado.
    return sancion, titular.persona_id, estado.nombre_estado


def apelar(sesion: Session, identificador: int, datos: Motivo, actor: Persona) -> None:
    sancion, titular, estado = _bloquear(sesion, identificador)
    if titular != actor.id:
        raise ErrorCasoUso(404, "Sanción no encontrada")
    if (
        estado != "ACTIVA"
        or sesion.scalar(
            select(ApelacionDeSancion.id_apelacion).where(
                ApelacionDeSancion.id_sancion == sancion.id_sancion
            )
        )
        is not None
    ):
        raise ErrorCasoUso(409, "La sanción ya fue apelada o no está activa")
    sesion.add(ApelacionDeSancion(id_sancion=sancion.id_sancion, descripcion=datos.motivo))
    sancion.id_estado = _estado(sesion, "APELADA")
    registrar_auditoria(
        sesion, actor, "SANCION_APELADA", "Sancion", identificador, {"motivo": datos.motivo}
    )


def resolver(sesion: Session, identificador: int, datos: DecisionSancion, actor: Persona) -> None:
    sancion, titular, estado = _bloquear(sesion, identificador)
    if titular == actor.id:
        raise ErrorCasoUso(403, "Otro administrador debe resolver esta sanción")
    transiciones = {
        "ratificar": ({"APELADA"}, "ACTIVA"),
        "anular": ({"ACTIVA", "APELADA"}, "ANULADA"),
        "cumplir": ({"ACTIVA"}, "CUMPLIDA"),
    }
    previos, destino = transiciones[datos.accion]
    if estado not in previos:
        raise ErrorCasoUso(409, "La acción no está disponible para el estado actual")
    if destino == "CUMPLIDA":
        sesion.add(CumplimientoDeSancion(id_sancion=identificador, descripcion=datos.motivo))
    sancion.id_estado = _estado(sesion, destino)
    registrar_auditoria(
        sesion,
        actor,
        "SANCION_RESUELTA",
        "Sancion",
        identificador,
        {"accion": datos.accion, "estado": destino, "motivo": datos.motivo},
    )
