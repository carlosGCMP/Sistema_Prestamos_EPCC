"""Reportes de solo lectura: totales y cantidades agrupadas por estado."""

from datetime import datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.application.comun import ahora
from app.infrastructure.modelos import (
    Bien,
    Categoria,
    FichaBien,
    Persona,
    Prestamo,
    Reserva,
    Solicitante,
    TipoBien,
    UnidadFisica,
)


def contar_registros(sesion: Session, modelo: Any) -> int:
    """COUNT cuenta toda la tabla, no solo las filas cargadas por la interfaz."""
    return int(sesion.scalar(select(func.count()).select_from(modelo)) or 0)


def contar_por_estado(sesion: Session, modelo: Any) -> dict[str, int]:
    """GROUP BY reúne los registros que comparten el mismo estado."""
    consulta = select(modelo.estado, func.count()).group_by(modelo.estado).order_by(modelo.estado)
    return {str(estado): cantidad for estado, cantidad in sesion.execute(consulta)}


def resumen(sesion: Session) -> dict[str, Any]:
    instante = ahora()
    estado_prestamo = Prestamo.expresion_estado_en(instante)
    prestamos: dict[str, int] = dict(
        sesion.execute(select(estado_prestamo, func.count()).group_by(estado_prestamo)).all()
    )
    prestamos.setdefault("ACTIVO", 0)
    prestamos.setdefault("VENCIDO", 0)
    fase_sql = Reserva.expresion_fase_en(instante)
    fases: dict[str, int] = {}
    estados: dict[str, int] = {}
    for estado, fase, cantidad in sesion.execute(
        select(Reserva.estado, fase_sql, func.count()).group_by(Reserva.estado, fase_sql)
    ):
        estados[str(estado)] = estados.get(str(estado), 0) + cantidad
        fases[str(fase)] = fases.get(str(fase), 0) + cantidad
    return {
        "generado_en": instante,
        "personas": contar_registros(sesion, Persona),
        "tipos": contar_registros(sesion, TipoBien),
        "categorias": contar_registros(sesion, Categoria),
        "unidades": contar_registros(sesion, UnidadFisica),
        "reservas": sum(estados.values()),
        "prestamos": sum(prestamos.values()),
        "inventario_por_estado": contar_por_estado(sesion, UnidadFisica),
        "reservas_por_estado": estados,
        "prestamos_por_estado": prestamos,
        "reservas_por_fase": fases,
    }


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
        select(Reserva, Persona.nombre_completo, UnidadFisica.codigo_inventario, Bien.nombre)
        .join(Solicitante, Solicitante.id == Reserva.solicitante_id)
        .join(Persona, Persona.id == Solicitante.persona_id)
        .join(UnidadFisica, UnidadFisica.id == Reserva.unidad_id)
        .join(UnidadFisica.ficha)
        .join(FichaBien.bien)
    )
    prestamos = (
        select(Prestamo, Persona.nombre_completo, UnidadFisica.codigo_inventario, Bien.nombre)
        .join(Solicitante, Solicitante.id == Prestamo.solicitante_id)
        .join(Persona, Persona.id == Solicitante.persona_id)
        .join(UnidadFisica, UnidadFisica.id == Prestamo.unidad_id)
        .join(UnidadFisica.ficha)
        .join(FichaBien.bien)
    )
    if persona_id is not None:
        reservas = reservas.where(Persona.id == persona_id)
        prestamos = prestamos.where(Persona.id == persona_id)
    if unidad_id is not None:
        reservas = reservas.where(UnidadFisica.id == unidad_id)
        prestamos = prestamos.where(UnidadFisica.id == unidad_id)
    if desde is not None:
        reservas = reservas.where(Reserva.inicio >= desde)
        prestamos = prestamos.where(Prestamo.inicio >= desde)
    if hasta is not None:
        reservas = reservas.where(Reserva.inicio < hasta)
        prestamos = prestamos.where(Prestamo.inicio < hasta)

    instante = ahora()
    desplazamiento = (pagina - 1) * limite
    return {
        "total_reservas": sesion.scalar(select(func.count()).select_from(reservas.subquery())),
        "total_prestamos": sesion.scalar(select(func.count()).select_from(prestamos.subquery())),
        "reservas": [
            {
                "id": str(r.id),
                "persona": nombre,
                "objeto": codigo,
                "bien": bien,
                "desde": r.inicio,
                "hasta": r.fin,
                "estado": r.fase_en(instante),
                "motivo": r.motivo_decision,
            }
            for r, nombre, codigo, bien in sesion.execute(
                reservas.order_by(Reserva.inicio.desc(), Reserva.id.desc())
                .offset(desplazamiento)
                .limit(limite)
            )
        ],
        "prestamos": [
            {
                "id": str(p.id),
                "persona": nombre,
                "objeto": codigo,
                "bien": bien,
                "desde": p.inicio,
                "hasta": p.vencimiento,
                "estado": p.estado_en(instante).value,
                "devuelto": p.fecha_devolucion,
            }
            for p, nombre, codigo, bien in sesion.execute(
                prestamos.order_by(Prestamo.inicio.desc(), Prestamo.id.desc())
                .offset(desplazamiento)
                .limit(limite)
            )
        ],
    }
