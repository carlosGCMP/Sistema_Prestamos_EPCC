"""Las siete políticas, en un solo lugar, para reservas y entregas."""

import json
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.application.comun import (
    ZONA_LIMA,
    ErrorCasoUso,
    ahora,
    instante_utc,
    registrar_auditoria,
    validar_horario_laboral,
)
from app.application.esquemas import AltaPolitica, PoliticaSalida
from app.core.configuracion import obtener_configuracion
from app.core.reglas import DIAS_POR_ROL, MAXIMO_BIENES, MINUTOS_MINIMOS_RESERVA
from app.infrastructure.modelos import (
    Bien,
    Categoria,
    EstadoPersona,
    EstadoReserva,
    EstadoUnidad,
    FichaBien,
    Persona,
    PoliticaPrestamo,
    Prestamo,
    Reserva,
    Rol,
    TipoBien,
    UnidadFisica,
    UnidadTiempo,
)
from app.infrastructure.modelos_prestamos import ESTADOS_PRESTAMO_ABIERTO
from app.infrastructure.modelos_sql import ReglasDelPrestamo, VersionDeLaPolitica
from app.infrastructure.semillas_politicas import guardar_version, resumen_politica


def contenido_politica(sesion: Session, politica: PoliticaPrestamo) -> dict[str, Any]:
    version = sesion.scalar(
        select(VersionDeLaPolitica)
        .where(
            VersionDeLaPolitica.id_politica == politica.id,
        )
        .order_by(VersionDeLaPolitica.id_version.desc())
        .limit(1)
    )
    if version is not None:
        try:
            contenido = json.loads(version.contenido)
        except ValueError:
            raise ErrorCasoUso(
                409, "El historial de la política no es válido; publica una nueva versión"
            ) from None
        if not isinstance(contenido, dict) or not isinstance(contenido.get("permitted"), bool):
            raise ErrorCasoUso(409, "Falta completar el historial de la política")
        permitido = contenido["permitted"]
    else:
        regla = sesion.scalar(
            select(ReglasDelPrestamo).where(
                ReglasDelPrestamo.id_tipo_bien == politica.tipo_bien_id,
                ReglasDelPrestamo.tipo_solicitante == politica.rol,
            )
        )
        if regla is None:
            raise ErrorCasoUso(
                409, "La política no tiene una regla asociada; publica una nueva versión"
            )
        permitido = regla.permitido
    return resumen_politica(politica, permitido)


def salida_politica(sesion: Session, politica: PoliticaPrestamo) -> PoliticaSalida:
    instante = ahora()
    estado = "VIGENTE"
    if not politica.activo or (politica.vigente_hasta and politica.vigente_hasta <= instante):
        estado = "FINALIZADA"
    elif politica.vigente_desde > instante:
        estado = "PROGRAMADA"
    return PoliticaSalida(
        id=politica.id,
        nombre=politica.nombre,
        rol=politica.rol,
        tipo_bien_id=politica.tipo_bien_id,
        version=politica.version,
        maximo_unidades=politica.maximo_unidades,
        duracion_maxima=politica.duracion_maxima,
        unidad_duracion=politica.unidad_duracion,
        permitido=contenido_politica(sesion, politica)["permitted"],
        vigente_desde=politica.vigente_desde,
        vigente_hasta=politica.vigente_hasta,
        activo=politica.activo,
        situacion=estado,
    )


def publicar_politica(sesion: Session, datos: AltaPolitica, actor: Persona) -> PoliticaPrestamo:
    tipo = sesion.scalar(
        select(TipoBien).where(TipoBien.id == datos.tipo_bien_id).with_for_update()
    )
    if tipo is None:
        raise ErrorCasoUso(404, "Tipo de bien no encontrado")
    inicio = (
        instante_utc(datos.vigente_desde, "Vigencia de inicio") if datos.vigente_desde else ahora()
    )
    fin = instante_utc(datos.vigente_hasta, "Vigencia de fin") if datos.vigente_hasta else None
    if fin is not None and fin <= inicio:
        raise ErrorCasoUso(422, "La vigencia de fin debe ser posterior al inicio")
    versiones = list(
        sesion.scalars(
            select(PoliticaPrestamo)
            .where(
                PoliticaPrestamo.tipo_bien_id == tipo.id,
                PoliticaPrestamo.rol == datos.rol,
            )
            .order_by(PoliticaPrestamo.version)
        )
    )
    if versiones and inicio <= max(p.vigente_desde for p in versiones):
        raise ErrorCasoUso(409, "La nueva versión debe iniciar después de las versiones publicadas")
    regla = sesion.scalar(
        select(ReglasDelPrestamo).where(
            ReglasDelPrestamo.id_tipo_bien == tipo.id,
            ReglasDelPrestamo.tipo_solicitante == datos.rol.value,
        )
    )
    if versiones and regla is not None:
        con_historial = set(
            sesion.scalars(
                select(VersionDeLaPolitica.id_politica).where(
                    VersionDeLaPolitica.id_politica.in_([anterior.id for anterior in versiones])
                )
            )
        )
        for anterior in versiones:
            # Las versiones antiguas leían el permiso de esta regla compartida.
            # Guardarlo antes de actualizar la regla preserva su vigencia e historial.
            if anterior.id not in con_historial:
                guardar_version(sesion, anterior, regla.permitido)
    for anterior in versiones:
        if anterior.vigente_hasta is None or anterior.vigente_hasta > inicio:
            anterior.vigente_hasta = inicio
    politica = PoliticaPrestamo(
        nombre=datos.nombre,
        rol=datos.rol,
        tipo_bien_id=tipo.id,
        version=max((p.version for p in versiones), default=0) + 1,
        maximo_unidades=datos.maximo_unidades,
        duracion_maxima=datos.duracion_maxima,
        unidad_duracion=UnidadTiempo.DIAS,
        modalidades_permitidas=["RETIRO", "EN_SITIO"],
        vigente_desde=inicio,
        vigente_hasta=fin,
    )
    sesion.add(politica)
    sesion.flush()
    if regla is None:
        regla = ReglasDelPrestamo(id_tipo_bien=tipo.id, tipo_solicitante=datos.rol.value)
        sesion.add(regla)
    regla.cantidad_maxima_bienes = datos.maximo_unidades
    regla.cantidad_maxima_prestamos = datos.maximo_unidades
    regla.permitido = datos.permitido
    guardar_version(sesion, politica, datos.permitido)
    registrar_auditoria(
        sesion,
        actor,
        "POLITICA_PUBLICADA",
        "PoliticaDelPrestamo",
        politica.id,
        resumen_politica(politica, datos.permitido),
    )
    return politica


def buscar_politica_vigente(
    sesion: Session, rol: Rol, tipo_id: int, fecha: datetime
) -> dict[str, Any]:
    politica = sesion.scalar(
        select(PoliticaPrestamo)
        .where(
            PoliticaPrestamo.rol == rol,
            PoliticaPrestamo.tipo_bien_id == tipo_id,
            PoliticaPrestamo.activo.is_(True),
            PoliticaPrestamo.vigente_desde <= fecha,
            (PoliticaPrestamo.vigente_hasta.is_(None) | (PoliticaPrestamo.vigente_hasta > fecha)),
        )
        .order_by(PoliticaPrestamo.version.desc())
        .limit(1)
    )
    if politica is None:
        raise ErrorCasoUso(409, "No hay una política vigente para este rol, tipo de bien y fecha")
    return contenido_politica(sesion, politica)


def validar_acceso(persona: Persona) -> None:
    if persona.rol.value not in DIAS_POR_ROL:
        raise ErrorCasoUso(403, "Solo estudiantes y docentes pueden solicitar reservas")
    if (
        persona.estado != EstadoPersona.ACTIVA
        or persona.cuenta is None
        or not persona.cuenta.activo
        or persona.solicitante is None
    ):
        raise ErrorCasoUso(409, "Se requiere una persona y cuenta activas")


def politica_anticipacion(instante: datetime) -> tuple[int, datetime]:
    minutos = obtener_configuracion().reservation_lead_minutes
    minimo = instante + timedelta(minutes=minutos)
    if minimo.second or minimo.microsecond:
        minimo = (minimo + timedelta(minutes=1)).replace(second=0, microsecond=0)
    return minutos, minimo.astimezone(ZONA_LIMA)


def validar_intervalo_solicitud(
    rol: Rol, inicio: datetime, fin: datetime, instante: datetime
) -> tuple[datetime, datetime]:
    """Valida el horario común a la búsqueda y a una nueva solicitud."""
    inicio = instante_utc(inicio, "Retiro")
    fin = instante_utc(fin, "Devolución")
    minutos, minimo = politica_anticipacion(instante)
    if inicio < minimo:
        fecha = minimo.strftime("%d/%m/%Y a las %H:%M")
        raise ErrorCasoUso(
            422,
            f"Solicita con {minutos} minutos de anticipación. "
            f"Elige un retiro desde {fecha} (Lima), dentro del horario de atención.",
        )
    if fin <= inicio:
        raise ErrorCasoUso(422, "La devolución debe ser posterior al retiro")
    if fin - inicio < timedelta(minutes=MINUTOS_MINIMOS_RESERVA):
        raise ErrorCasoUso(422, f"La reserva debe durar al menos {MINUTOS_MINIMOS_RESERVA} minutos")
    validar_horario_laboral(inicio, "Retiro")
    validar_horario_laboral(fin, "Devolución")
    dias = DIAS_POR_ROL[rol.value]
    if fin - inicio > timedelta(days=dias):
        raise ErrorCasoUso(422, f"La duración máxima para tu rol es de {dias} días corridos")
    return inicio, fin


def validar_disponibilidad(unidad: UnidadFisica) -> int:
    ficha = unidad.ficha
    categoria = ficha.bien.categoria
    tipo = categoria.tipo_bien
    if (
        unidad.estado != EstadoUnidad.DISPONIBLE
        or not ficha.activo
        or not categoria.activo
        or not tipo.activo
        or not tipo.prestable
    ):
        raise ErrorCasoUso(409, "La unidad o su catálogo no están disponibles para reservar")
    return tipo.id


class CruceReserva(ErrorCasoUso):
    def __init__(self, reserva_id: int, inicio: datetime, fin: datetime) -> None:
        super().__init__(409, "El intervalo se cruza con una reserva confirmada de esta unidad")
        self.reserva_id = reserva_id
        self.inicio = inicio
        self.fin = fin


def asegurar_sin_cruces(
    sesion: Session,
    unidad_id: int,
    inicio: datetime,
    fin: datetime,
    *,
    reserva_excluida: int | None = None,
) -> None:
    consulta = select(Reserva.id, Reserva.inicio, Reserva.fin).where(
        Reserva.unidad_id == unidad_id,
        Reserva.estado == EstadoReserva.CONFIRMADA,
        Reserva.inicio < fin,
        Reserva.fin > inicio,
    )
    if reserva_excluida is not None:
        consulta = consulta.where(Reserva.id != reserva_excluida)
    cruce = sesion.execute(consulta.order_by(Reserva.inicio, Reserva.id).limit(1)).first()
    if cruce is not None:
        raise CruceReserva(*cruce)
    asegurar_unidad_sin_prestamo(sesion, unidad_id)


def asegurar_unidad_sin_prestamo(sesion: Session, unidad_id: int) -> None:
    prestamo = sesion.scalar(
        select(Prestamo.id)
        .where(Prestamo.unidad_id == unidad_id, Prestamo.estado.in_(ESTADOS_PRESTAMO_ABIERTO))
        .limit(1)
    )
    if prestamo is not None:
        raise ErrorCasoUso(409, "La unidad tiene un préstamo abierto; primero debe devolverse")


def validar_cantidad(
    sesion: Session,
    solicitante_id: int,
    tipo_id: int,
    inicio: datetime,
    fin: datetime,
    maximo: int,
    *,
    reserva_excluida: int | None = None,
) -> None:
    unidades_tipo = (
        select(UnidadFisica.id)
        .join(FichaBien)
        .join(Bien)
        .join(Categoria)
        .where(Categoria.tipo_bien_id == tipo_id)
    )
    # Una devolución pendiente sigue ocupando cupo, aunque haya pasado el vencimiento.
    comprometidos = (
        sesion.scalar(
            select(func.count(Prestamo.id)).where(
                Prestamo.solicitante_id == solicitante_id,
                Prestamo.unidad_id.in_(unidades_tipo),
                Prestamo.estado.in_(ESTADOS_PRESTAMO_ABIERTO),
            )
        )
        or 0
    )
    base = comprometidos + 1  # Incluye el bien solicitado.
    eventos = [(inicio, base), (fin, -base)]
    reservas = sesion.scalars(
        select(Reserva).where(
            Reserva.solicitante_id == solicitante_id,
            Reserva.unidad_id.in_(unidades_tipo),
            Reserva.estado == EstadoReserva.CONFIRMADA,
            Reserva.inicio < fin,
            Reserva.fin > inicio,
        )
    ).all()
    for reserva in reservas:
        if reserva.id != reserva_excluida:
            eventos.extend([(max(inicio, reserva.inicio), 1), (min(fin, reserva.fin), -1)])
    cantidad = 0
    # El final no se incluye: devolver a las 10 permite reservar desde las 10.
    for _, cambio in sorted(eventos, key=lambda evento: (evento[0], evento[1])):
        cantidad += cambio
        if cantidad > maximo:
            raise ErrorCasoUso(
                409, f"El límite es {maximo} bienes simultáneos de este tipo por persona"
            )


def validar_reserva(
    sesion: Session,
    persona: Persona,
    unidad: UnidadFisica,
    inicio: datetime,
    fin: datetime,
    *,
    reserva_excluida: int | None = None,
    politica: dict[str, Any] | None = None,
) -> dict[str, Any]:
    validar_acceso(persona)
    validar_horario_laboral(inicio, "Inicio")
    validar_horario_laboral(fin, "Fin")
    tipo_id = validar_disponibilidad(unidad)
    aplicada = (
        politica
        if politica is not None
        else buscar_politica_vigente(sesion, persona.rol, tipo_id, inicio)
    )
    if not aplicada["permitted"]:
        raise ErrorCasoUso(403, "La política no permite reservar este tipo de bien para tu rol")
    rol_politica = aplicada.get("role", persona.rol.value)
    dias = int(aplicada["max_duration"])
    maximo = int(aplicada["max_units"])
    if (
        aplicada["duration_unit"] != UnidadTiempo.DIAS.value
        or dias < 1
        or dias > DIAS_POR_ROL.get(rol_politica, 0)
        or not 1 <= maximo <= MAXIMO_BIENES
    ):
        raise ErrorCasoUso(
            409, "La política no cumple los límites acordados; publica una versión válida"
        )
    if fin - inicio > timedelta(days=dias):
        raise ErrorCasoUso(422, f"La duración máxima para este rol y tipo es {dias} días corridos")
    asegurar_sin_cruces(sesion, unidad.id, inicio, fin, reserva_excluida=reserva_excluida)
    assert persona.solicitante is not None
    validar_cantidad(
        sesion,
        persona.solicitante.id,
        tipo_id,
        inicio,
        fin,
        maximo,
        reserva_excluida=reserva_excluida,
    )
    return aplicada
