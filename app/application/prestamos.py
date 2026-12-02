"""Entrega y devolución de unidades provenientes de reservas confirmadas."""

from datetime import datetime, time, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.application.comun import (
    ErrorCasoUso,
    ahora,
    bloquear_solicitante,
    bloquear_unidad,
    instante_utc,
    registrar_auditoria,
    validar_horario_laboral,
)
from app.application.esquemas import AltaPrestamo, PrestamoSalida, RegistroDevolucion
from app.application.reglas_reserva import validar_reserva
from app.infrastructure.modelos import (
    Administrador,
    Cuenta,
    EstadoPrestamo,
    EstadoReserva,
    EstadoUnidad,
    EventoAuditoria,
    Persona,
    Prestamo,
    Reserva,
    Solicitante,
    UnidadFisica,
)
from app.infrastructure.modelos_prestamos import ESTADOS_PRESTAMO_ABIERTO
from app.infrastructure.modelos_sql import (
    DevolucionDelPrestamo,
    EntregaDelPrestamo,
    PrestamoAprobadoDeReserva,
    RegistroBienesFisicosPrestamo,
    RegistroDeReserva,
)


def entregar(
    sesion: Session, datos: AltaPrestamo, actor: Persona, *, instante: datetime | None = None
) -> Prestamo:
    referencia = sesion.get(Reserva, datos.reserva_origen_id)
    if referencia is None:
        raise ErrorCasoUso(404, "Reserva no encontrada")
    persona = bloquear_solicitante(sesion, referencia.solicitante_id)
    unidad = bloquear_unidad(sesion, referencia.unidad_id)
    reserva = sesion.scalar(
        select(Reserva)
        .where(Reserva.id == referencia.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    assert reserva is not None
    inicio = instante if instante is not None else ahora()
    fin = instante_utc(datos.vencimiento, "Vencimiento")
    if reserva.estado != EstadoReserva.CONFIRMADA:
        raise ErrorCasoUso(409, "La entrega requiere una reserva confirmada y no atendida")
    if not reserva.inicio <= inicio < reserva.fin:
        raise ErrorCasoUso(409, "La entrega debe realizarse dentro del horario de la reserva")
    if fin <= inicio or fin > reserva.fin:
        raise ErrorCasoUso(422, "El vencimiento debe ser futuro y no superar el fin de la reserva")
    registro = sesion.scalar(
        select(RegistroDeReserva).where(RegistroDeReserva.id_solicitud == reserva.id)
    )
    if registro is None:
        raise ErrorCasoUso(409, "La reserva confirmada no tiene su registro de aprobación")
    evento = sesion.scalar(
        select(EventoAuditoria)
        .where(
            EventoAuditoria.tipo_entidad == "SolicitudDeReserva",
            EventoAuditoria.entidad_id == str(reserva.id),
            EventoAuditoria.accion == "RESERVA_CONFIRMADA",
        )
        .order_by(EventoAuditoria.id.desc())
        .limit(1)
    )
    conservada = evento.detalles.get("politica") if evento else None
    politica = validar_reserva(
        sesion,
        persona,
        unidad,
        inicio,
        fin,
        reserva_excluida=reserva.id,
        politica=conservada if isinstance(conservada, dict) else None,
    )
    assert actor.cuenta is not None and actor.cuenta.administrador is not None

    # Esta tabla usa DATE. Su fin resume los días cubiertos, como límite exclusivo.
    # Las horas exactas siempre se conservan y validan en préstamo y reserva.
    fin_dias = (
        fin.date()
        if fin.timetz().replace(tzinfo=None) == time.min
        else fin.date() + timedelta(days=1)
    )
    aprobacion = PrestamoAprobadoDeReserva(
        id_reserva=registro.id_reserva,
        fecha_inicio=inicio.date(),
        fecha_fin=fin_dias,
    )
    sesion.add(aprobacion)
    sesion.flush()
    prestamo = Prestamo(
        solicitante_id=reserva.solicitante_id,
        administrador_id=actor.cuenta.administrador.id,
        unidad_id=unidad.id,
        reserva_origen_id=reserva.id,
        aprobacion_id=aprobacion.id_prestamo_aprobado,
        inicio=inicio,
        vencimiento=fin,
        modalidad=datos.modalidad,
        condicion_entrega=datos.condicion_entrega,
        accesorios_entregados=datos.accesorios_entregados,
        politica_aplicada=politica,
    )
    reserva.estado = EstadoReserva.ATENDIDA
    registro.estado = EstadoReserva.ATENDIDA.value
    unidad.estado = EstadoUnidad.PRESTADA
    sesion.add(prestamo)
    sesion.flush()
    sesion.add_all(
        [
            EntregaDelPrestamo(
                id_prestamo=prestamo.id, fecha_entrega=inicio, observaciones=datos.observaciones
            ),
            RegistroBienesFisicosPrestamo(id_prestamo=prestamo.id, id_unidad_fisica=unidad.id),
        ]
    )
    registrar_auditoria(
        sesion, actor, "PRESTAMO_ENTREGADO", "Prestamo", prestamo.id, {"politica": politica}
    )
    return prestamo


def devolver(
    sesion: Session,
    identificador: int,
    datos: RegistroDevolucion,
    actor: Persona,
    *,
    instante: datetime | None = None,
) -> Prestamo:
    referencia = sesion.get(Prestamo, identificador)
    if referencia is None:
        raise ErrorCasoUso(404, "Préstamo no encontrado")
    solicitante = sesion.get(Solicitante, referencia.solicitante_id)
    # Una cuenta desactivada también debe poder devolver sus bienes mediante un administrador.
    if solicitante is not None:
        sesion.scalar(select(Persona).where(Persona.id == solicitante.persona_id).with_for_update())
    unidad = bloquear_unidad(sesion, referencia.unidad_id)
    prestamo = sesion.scalar(
        select(Prestamo)
        .where(Prestamo.id == identificador)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    assert prestamo is not None
    if prestamo.estado not in ESTADOS_PRESTAMO_ABIERTO:
        raise ErrorCasoUso(409, "El préstamo ya fue devuelto")
    momento = instante if instante is not None else ahora()
    fecha = (
        instante_utc(datos.fecha_devolucion, "Devolución") if datos.fecha_devolucion else momento
    )
    if fecha < prestamo.inicio or fecha > momento:
        raise ErrorCasoUso(422, "La devolución no puede ser futura ni anterior a la entrega")
    validar_horario_laboral(fecha, "Devolución")
    if datos.destino == EstadoUnidad.PRESTADA:
        raise ErrorCasoUso(422, "La unidad devuelta no puede seguir en estado prestada")
    prestamo.fecha_devolucion = fecha
    prestamo.condicion_devolucion = datos.condicion
    prestamo.accesorios_recibidos = datos.accesorios
    prestamo.destino_unidad = datos.destino
    prestamo.fecha_cierre = fecha
    prestamo.estado = EstadoPrestamo.DEVUELTO
    unidad.estado = datos.destino
    unidad.condicion = datos.condicion
    unidad.accesorios = datos.accesorios
    sesion.add(
        DevolucionDelPrestamo(
            id_prestamo=prestamo.id, fecha_devolucion=fecha, observaciones=datos.condicion
        )
    )
    registrar_auditoria(
        sesion,
        actor,
        "PRESTAMO_DEVUELTO",
        "Prestamo",
        prestamo.id,
        {"destino": datos.destino.value},
    )
    return prestamo


def salida_prestamo(
    sesion: Session, prestamo: Prestamo, *, instante: datetime | None = None
) -> PrestamoSalida:
    solicitante = sesion.get(Solicitante, prestamo.solicitante_id)
    persona = sesion.get(Persona, solicitante.persona_id) if solicitante else None
    administrador = sesion.get(Administrador, prestamo.administrador_id)
    cuenta = sesion.get(Cuenta, administrador.cuenta_id) if administrador else None
    unidad = sesion.get(UnidadFisica, prestamo.unidad_id)
    instante = instante or ahora()
    abierto = prestamo.estado in ESTADOS_PRESTAMO_ABIERTO
    referencia = instante if abierto else (prestamo.fecha_devolucion or prestamo.vencimiento)
    retraso = max(0, int((referencia - prestamo.vencimiento).total_seconds() // 60))
    return PrestamoSalida(
        id=prestamo.id,
        solicitante_id=prestamo.solicitante_id,
        persona_id=solicitante.persona_id if solicitante else None,
        administrador_id=prestamo.administrador_id,
        unidad_id=prestamo.unidad_id,
        reserva_origen_id=prestamo.reserva_origen_id,
        inicio=prestamo.inicio,
        vencimiento=prestamo.vencimiento,
        modalidad=prestamo.modalidad,
        estado=prestamo.estado_en(instante),
        fecha_devolucion=prestamo.fecha_devolucion,
        condicion_devolucion=prestamo.condicion_devolucion,
        codigo_unidad=unidad.codigo_inventario if unidad else str(prestamo.unidad_id),
        nombre_solicitante=persona.nombre_completo if persona else "Solicitante",
        nombre_administrador=cuenta.persona.nombre_completo if cuenta else "Administrador",
        minutos_retraso=retraso,
        condicion_entrega=prestamo.condicion_entrega,
        accesorios_entregados=prestamo.accesorios_entregados,
        accesorios_recibidos=prestamo.accesorios_recibidos,
        politica_aplicada=prestamo.politica_aplicada,
    )
