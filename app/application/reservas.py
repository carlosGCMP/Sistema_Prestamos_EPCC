"""Solicitud, decisión y cancelación de reservas."""

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.application.comun import (
    ZONA_LIMA,
    ErrorCasoUso,
    ahora,
    bloquear_solicitante,
    bloquear_unidad,
    registrar_auditoria,
)
from app.application.politicas import (
    CruceReserva,
    validar_acceso,
    validar_intervalo_solicitud,
    validar_reserva,
)
from app.application.sanciones import tiene_bloqueo
from app.infrastructure.modelos import (
    EstadoReserva,
    Persona,
    Reserva,
    UnidadFisica,
)
from app.infrastructure.modelos_sql import RegistroDeReserva


def solicitar_reserva(
    sesion: Session,
    persona: Persona,
    unidad_id: int,
    inicio: datetime,
    fin: datetime,
    uso_previsto: str,
) -> Reserva:
    validar_acceso(persona)
    assert persona.solicitante is not None
    persona = bloquear_solicitante(sesion, persona.solicitante.id)
    # El rol pudo cambiar mientras se esperaba el bloqueo.
    validar_acceso(persona)
    inicio, fin = validar_intervalo_solicitud(persona.rol, inicio, fin, ahora())
    assert persona.solicitante is not None
    if tiene_bloqueo(sesion, persona.solicitante.id):
        raise ErrorCasoUso(403, "Tienes un bloqueo de reservas activo. Consulta Mis sanciones.")
    unidad = sesion.get(UnidadFisica, unidad_id)
    if unidad is None:
        raise ErrorCasoUso(404, "Unidad física no encontrada")
    # Rol, cuenta, disponibilidad, cruces, cupo y política: validar_reserva los
    # comprueba en un solo lugar (app/application/politicas.py).
    politica = validar_reserva(sesion, persona, unidad, inicio, fin)

    reserva = Reserva(
        solicitante_id=persona.solicitante.id,
        unidad_id=unidad.id,
        inicio=inicio,
        fin=fin,
        uso_previsto=uso_previsto,
    )
    sesion.add(reserva)
    sesion.flush()
    registrar_auditoria(
        sesion,
        persona,
        "RESERVA_SOLICITADA",
        "SolicitudDeReserva",
        reserva.id,
        {"politica": politica},
    )
    return reserva


def _intervalo_lima(inicio: datetime, fin: datetime) -> str:
    desde, hasta = inicio.astimezone(ZONA_LIMA), fin.astimezone(ZONA_LIMA)
    con_segundos = any(fecha.second or fecha.microsecond for fecha in (desde, hasta))
    formato_hora = "%H:%M:%S" if con_segundos else "%H:%M"
    formato_fin = formato_hora if desde.date() == hasta.date() else "%d/%m/%Y " + formato_hora
    return f"{desde:%d/%m/%Y} de {desde:{formato_hora}} a {hasta:{formato_fin}}"


def decidir_reserva(
    sesion: Session,
    reserva_id: int,
    administrador: Persona,
    confirmar: bool,
    motivo: str | None,
    *,
    retiro_inmediato: bool = False,
) -> Reserva:
    if retiro_inmediato and not confirmar:
        raise ErrorCasoUso(422, "El retiro inmediato requiere confirmar la reserva")
    referencia = sesion.get(Reserva, reserva_id)
    if referencia is None:
        raise ErrorCasoUso(404, "Reserva no encontrada")

    persona: Persona | None = None
    unidad: UnidadFisica | None = None
    if confirmar:
        if administrador.solicitante and administrador.solicitante.id == referencia.solicitante_id:
            raise ErrorCasoUso(403, "Un administrador no puede confirmar su propia reserva")
        # El mismo orden que en la entrega evita cruces entre bloqueos.
        persona = bloquear_solicitante(sesion, referencia.solicitante_id)
        unidad = bloquear_unidad(sesion, referencia.unidad_id)

    reserva = sesion.scalar(
        select(Reserva)
        .where(Reserva.id == reserva_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if reserva is None:
        raise ErrorCasoUso(404, "Reserva no encontrada")
    if reserva.estado != EstadoReserva.PENDIENTE:
        raise ErrorCasoUso(409, "Solo se pueden decidir reservas pendientes")
    if not confirmar and (not motivo or not motivo.strip()):
        raise ErrorCasoUso(422, "El rechazo requiere un motivo")

    detalles: dict[str, object] = {"reason": motivo}
    if confirmar:
        assert unidad is not None
        inicio, fin = reserva.inicio, reserva.fin
        momento = ahora()
        if inicio <= momento:
            raise ErrorCasoUso(409, "La reserva debe confirmarse antes de su inicio")
        if retiro_inmediato:
            inicio, fin = momento, momento + (fin - inicio)
        assert persona is not None
        if tiene_bloqueo(sesion, reserva.solicitante_id):
            raise ErrorCasoUso(409, "El solicitante tiene un bloqueo de reservas activo")
        # Cruces, disponibilidad, cupo y política: validar_reserva los comprueba
        # en un solo lugar (app/application/politicas.py).
        try:
            politica = validar_reserva(
                sesion, persona, unidad, inicio, fin, reserva_excluida=reserva.id
            )
        except CruceReserva as cruce:
            if not retiro_inmediato:
                raise
            raise ErrorCasoUso(
                cruce.status_code,
                f"No se pudo adelantar el retiro: el intervalo propuesto "
                f"({_intervalo_lima(inicio, fin)}) se cruza con la reserva confirmada "
                f"#{cruce.reserva_id} ({_intervalo_lima(cruce.inicio, cruce.fin)}). "
                "Horas de Lima. La solicitud sigue pendiente para su turno original.",
            ) from cruce
        detalles["politica"] = politica
        if retiro_inmediato:
            detalles["horario_original"] = {
                "starts_at": reserva.inicio.isoformat(),
                "ends_at": reserva.fin.isoformat(),
            }
            reserva.inicio, reserva.fin = inicio, fin
        reserva.estado = EstadoReserva.CONFIRMADA
        sesion.add(
            RegistroDeReserva(
                id_solicitud=reserva.id,
                id_solicitante=reserva.solicitante_id,
                id_unidad_fisica=reserva.unidad_id,
                fecha_reserva=reserva.inicio,
                fecha_expiracion=reserva.fin,
                estado=EstadoReserva.CONFIRMADA.value,
            )
        )
    else:
        reserva.estado = EstadoReserva.RECHAZADA
        reserva.motivo_decision = motivo

    registrar_auditoria(
        sesion,
        administrador,
        "RESERVA_CONFIRMADA" if confirmar else "RESERVA_RECHAZADA",
        "SolicitudDeReserva",
        reserva.id,
        detalles,
    )
    return reserva


def cancelar_reserva(
    sesion: Session, reserva_id: int, actor: Persona, motivo: str | None
) -> Reserva:
    reserva = sesion.scalar(
        select(Reserva)
        .where(Reserva.id == reserva_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if reserva is None:
        raise ErrorCasoUso(404, "Reserva no encontrada")
    titular = actor.solicitante is not None and reserva.solicitante_id == actor.solicitante.id
    if not titular and not actor.es_admin:
        raise ErrorCasoUso(403, "Solo el titular o personal autorizado puede cancelar la reserva")
    if reserva.estado not in (EstadoReserva.PENDIENTE, EstadoReserva.CONFIRMADA):
        raise ErrorCasoUso(409, "La reserva ya no puede cancelarse")
    if actor.es_admin:
        if not motivo or not motivo.strip():
            raise ErrorCasoUso(422, "El administrador debe indicar el motivo de cancelación")
    elif reserva.inicio <= ahora():
        raise ErrorCasoUso(409, "El solicitante solo puede cancelar antes del inicio")
    reserva.estado = EstadoReserva.CANCELADA
    reserva.motivo_decision = motivo
    registro = sesion.scalar(
        select(RegistroDeReserva).where(RegistroDeReserva.id_solicitud == reserva.id)
    )
    if registro is not None:
        registro.estado = EstadoReserva.CANCELADA.value
    registrar_auditoria(sesion, actor, "RESERVA_CANCELADA", "SolicitudDeReserva", reserva.id)
    return reserva
