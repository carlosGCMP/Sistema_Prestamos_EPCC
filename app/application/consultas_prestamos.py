"""Listados y totales de préstamos sujetos al alcance de la cuenta."""

from typing import Literal

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from app.application import prestamos
from app.application.comun import ahora
from app.application.esquemas import BandejaPrestamos, PrestamoSalida
from app.infrastructure.modelos import EstadoPrestamo, Persona, Prestamo
from app.infrastructure.modelos_prestamos import ESTADOS_PRESTAMO_ABIERTO

FiltroPrestamo = Literal["ABIERTOS", "VENCIDO", "DEVUELTO"]


def _prestamos_visibles(actor: Persona) -> Select[Prestamo]:
    consulta = select(Prestamo)
    if actor.es_admin:
        return consulta
    return consulta.where(
        Prestamo.solicitante_id == (actor.solicitante.id if actor.solicitante else None)
    )


def listar_prestamos(
    actor: Persona,
    sesion: Session,
    limite: int = 100,
    prestamo_id: int | None = None,
) -> list[PrestamoSalida]:
    consulta = _prestamos_visibles(actor)
    if prestamo_id is not None:
        consulta = consulta.where(Prestamo.id == prestamo_id)
    instante = ahora()
    return [
        prestamos.salida_prestamo(sesion, fila, instante=instante)
        for fila in sesion.scalars(
            consulta.order_by(Prestamo.fecha_registro.desc(), Prestamo.id.desc()).limit(limite)
        )
    ]


def vista_prestamos(
    actor: Persona,
    sesion: Session,
    filtro: FiltroPrestamo | None = None,
    pagina: int = 1,
    limite: int = 25,
) -> BandejaPrestamos:
    consulta = _prestamos_visibles(actor)
    instante = ahora()
    abiertos = consulta.where(Prestamo.estado.in_(ESTADOS_PRESTAMO_ABIERTO))
    vencidos = abiertos.where(Prestamo.vencimiento < instante)
    cantidad_abierta = sesion.scalar(select(func.count()).select_from(abiertos.subquery())) or 0
    cantidad_vencida = sesion.scalar(select(func.count()).select_from(vencidos.subquery())) or 0
    if filtro == "ABIERTOS":
        filtrada, total = abiertos, cantidad_abierta
    elif filtro == "VENCIDO":
        filtrada, total = vencidos, cantidad_vencida
    else:
        filtrada = (
            consulta.where(Prestamo.estado == EstadoPrestamo.DEVUELTO) if filtro else consulta
        )
        total = sesion.scalar(select(func.count()).select_from(filtrada.subquery())) or 0
    if filtro in ("ABIERTOS", "VENCIDO"):
        filtrada = filtrada.order_by(Prestamo.vencimiento, Prestamo.id)
    else:
        filtrada = filtrada.order_by(Prestamo.fecha_registro.desc(), Prestamo.id.desc())
    filas = sesion.scalars(filtrada.offset((pagina - 1) * limite).limit(limite))
    return BandejaPrestamos(
        prestamos=[prestamos.salida_prestamo(sesion, fila, instante=instante) for fila in filas],
        total=total,
        total_abiertos=cantidad_abierta,
        total_vencidos=cantidad_vencida,
    )
