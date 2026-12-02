"""Solicitud, decisión y cancelación de reservas."""

from typing import Literal

from fastapi import APIRouter, Query
from sqlalchemy import case, select
from sqlalchemy.orm import joinedload

from app.application.comun import MINUTOS_JORNADA, ahora
from app.application.esquemas import (
    AnticipacionReserva,
    DecisionReserva,
    Identificador,
    ReservaSalida,
    SolicitudReserva,
)
from app.application.reglas_reserva import politica_anticipacion
from app.application.reservas import cancelar_reserva, decidir_reserva, solicitar_reserva
from app.core.reglas import MINUTOS_MINIMOS_RESERVA
from app.core.seguridad import ActorAdministrador, ActorAutenticado, SesionPeticion
from app.infrastructure.modelos import FichaBien, Reserva, Solicitante, UnidadFisica

router = APIRouter()


@router.post(
    "/reservations",
    response_model=ReservaSalida,
    status_code=201,
    tags=["reservas"],
    operation_id="request_reservation_reservations_post",
)
def registrar_solicitud(
    datos: SolicitudReserva, actor: ActorAutenticado, sesion: SesionPeticion
) -> Reserva:
    return solicitar_reserva(
        sesion, actor, datos.unidad_id, datos.inicio, datos.fin, datos.uso_previsto
    )


@router.get(
    "/reservations/timing",
    tags=["reservas"],
    operation_id="reservation_timing_reservations_timing_get",
)
def consultar_anticipacion(_actor: ActorAutenticado) -> AnticipacionReserva:
    minutos, minimo = politica_anticipacion(ahora())
    return AnticipacionReserva(
        minutos_anticipacion=minutos,
        duracion_minima_minutos=MINUTOS_MINIMOS_RESERVA,
        inicio_mas_temprano=minimo,
        duracion_jornada_minutos=MINUTOS_JORNADA,
    )


@router.get(
    "/reservations",
    response_model=list[ReservaSalida],
    tags=["reservas"],
    operation_id="list_reservations_reservations_get",
)
def listar_reservas(
    actor: ActorAutenticado,
    sesion: SesionPeticion,
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0, le=2147483647),
    phase: Literal["PENDIENTE", "POR_INICIAR", "EN_CURSO", "SIN_REVISION", "SIN_ENTREGA"]
    | None = None,
    prioritize: bool = False,
) -> list[Reserva]:
    # El listado se puede mostrar sin consultar otro catálogo paginado.
    consulta = select(Reserva).options(
        joinedload(Reserva.solicitante).joinedload(Solicitante.persona),
        joinedload(Reserva.unidad).joinedload(UnidadFisica.ficha).joinedload(FichaBien.bien),
    )
    if not actor.es_admin:
        if actor.solicitante is None:
            return []
        consulta = consulta.where(Reserva.solicitante_id == actor.solicitante.id)
    fase = Reserva.expresion_fase_en(ahora())
    if phase is not None:
        consulta = consulta.where(fase == phase)
    if prioritize:
        # La bandeja prioriza confirmaciones próximas y entregas en curso antes del historial.
        orden = case((fase == "PENDIENTE", 0), (fase == "EN_CURSO", 1), else_=2)
        consulta = consulta.order_by(orden, case((fase == "PENDIENTE", Reserva.inicio)))
    consulta = consulta.order_by(Reserva.inicio.desc(), Reserva.id.desc())
    return list(sesion.scalars(consulta.offset(offset).limit(limit)))


@router.post(
    "/reservations/{reservation_id}/decision",
    response_model=ReservaSalida,
    tags=["reservas"],
    operation_id="decide_reservation_route_reservations__reservation_id__decision_post",
)
def registrar_decision(
    reservation_id: Identificador,
    datos: DecisionReserva,
    actor: ActorAdministrador,
    sesion: SesionPeticion,
) -> Reserva:
    return decidir_reserva(
        sesion,
        reservation_id,
        actor,
        datos.confirmar,
        datos.motivo,
        retiro_inmediato=datos.retiro_inmediato,
    )


@router.post(
    "/reservations/{reservation_id}/cancel",
    response_model=ReservaSalida,
    tags=["reservas"],
    operation_id="cancel_reservation_route_reservations__reservation_id__cancel_post",
)
def registrar_cancelacion(
    reservation_id: Identificador,
    actor: ActorAutenticado,
    sesion: SesionPeticion,
    reason: str | None = Query(default=None, max_length=1000),
) -> Reserva:
    return cancelar_reserva(sesion, reservation_id, actor, reason)
