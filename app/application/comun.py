"""Errores, fechas y auditoría compartidos por los módulos del aplicativo."""

from datetime import UTC, datetime
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.reglas import ahora as ahora
from app.infrastructure.modelos import (
    EstadoPersona,
    EventoAuditoria,
    Persona,
    Solicitante,
    UnidadFisica,
)
from app.infrastructure.modelos_sql import HistorialDeCambios, TipoDeEvento


class ErrorCasoUso(Exception):
    def __init__(self, status_code: int, detail: str) -> None:
        self.status_code = status_code
        self.detail = detail
        super().__init__(detail)


def instante_utc(valor: datetime, campo: str) -> datetime:
    if valor.tzinfo is None or valor.utcoffset() is None:
        raise ErrorCasoUso(422, f"{campo} debe incluir zona horaria")
    return valor.astimezone(UTC)


ZONA_LIMA = ZoneInfo("America/Lima")


def bloquear_solicitante(sesion: Session, identificador: int) -> Persona:
    solicitante = sesion.get(Solicitante, identificador)
    if solicitante is None:
        raise ErrorCasoUso(404, "Solicitante no encontrado")
    persona = sesion.scalar(
        select(Persona)
        .where(Persona.id == solicitante.persona_id)
        .options(selectinload(Persona.cuenta))
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if persona is None or persona.estado != EstadoPersona.ACTIVA:
        raise ErrorCasoUso(409, "La persona solicitante no está activa")
    if persona.cuenta is None or not persona.cuenta.activo:
        raise ErrorCasoUso(409, "Se requiere una cuenta activa")
    return persona


def bloquear_unidad(sesion: Session, identificador: int) -> UnidadFisica:
    unidad = sesion.scalar(
        select(UnidadFisica)
        .where(UnidadFisica.id == identificador)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if unidad is None:
        raise ErrorCasoUso(404, "Unidad física no encontrada")
    return unidad


def registrar_auditoria(
    sesion: Session,
    actor: Persona | None,
    accion: str,
    entidad: str,
    identificador: int | str,
    detalles: dict[str, Any] | None = None,
) -> None:
    tipo = sesion.scalar(select(TipoDeEvento).where(TipoDeEvento.nombre_tipo_evento == "OPERACION"))
    if tipo is None:
        raise ErrorCasoUso(500, "Falta inicializar el catálogo de auditoría")
    evento = EventoAuditoria(
        actor_id=actor.cuenta.id if actor and actor.cuenta else None,
        tipo_evento_id=tipo.id_tipo_evento,
        tipo_actor="USUARIO" if actor else "PROCESO_AUTOMATICO",
        accion=accion,
        tipo_entidad=entidad,
        entidad_id=str(identificador),
        detalles=detalles or {},
    )
    sesion.add(evento)
    sesion.flush()
    sesion.add(HistorialDeCambios(id_registro=evento.id, descripcion=accion))
