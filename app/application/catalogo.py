"""Altas de tipos, categorías, fichas y unidades físicas."""

from collections.abc import Iterable, Iterator
from datetime import date, datetime, timedelta

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.application.comun import (
    APERTURA,
    CIERRE,
    ZONA_LIMA,
    ErrorCasoUso,
    ahora,
    bloquear_unidad,
    registrar_auditoria,
    validar_horario_laboral,
)
from app.application.esquemas import (
    AltaBienInventario,
    AltaFichaBien,
    AltaUnidad,
    CambioEstadoUnidad,
    LimitesReserva,
    TurnoReserva,
    UnidadDisponibleSalida,
    UnidadPublicaSalida,
)
from app.application.reglas_reserva import (
    asegurar_unidad_sin_prestamo,
    politica_anticipacion,
    validar_acceso,
    validar_intervalo_solicitud,
    validar_reserva,
)
from app.application.sanciones import tiene_bloqueo
from app.core.reglas import SERIES_SIN_ASIGNAR, generar_numero_serie
from app.infrastructure.modelos import (
    Bien,
    Categoria,
    EstadoReserva,
    EstadoUnidad,
    FichaBien,
    Persona,
    Reserva,
    TipoBien,
    UnidadFisica,
)
from app.infrastructure.modelos_inventario import CLAVE_NUMERO_SERIE
from app.infrastructure.modelos_sql import CaracteristicaDelBien, UbicacionDelBien
from app.infrastructure.semillas_politicas import crear_predeterminadas


def crear_categoria(
    sesion: Session, nombre: str, descripcion: str | None, actor: Persona, tipo_bien_id: int
) -> Categoria:
    tipo = sesion.get(TipoBien, tipo_bien_id)
    if tipo is None or not tipo.activo:
        raise ErrorCasoUso(404, "Tipo de bien no encontrado o inactivo")
    categoria = Categoria(nombre=nombre, descripcion=descripcion, tipo_bien_id=tipo.id)
    sesion.add(categoria)
    sesion.flush()
    registrar_auditoria(sesion, actor, "CATEGORIA_CREADA", "CategoriaDelBien", categoria.id)
    return categoria


def crear_tipo_bien(sesion: Session, nombre: str, prestable: bool, actor: Persona) -> TipoBien:
    tipo_bien = TipoBien(nombre=nombre, prestable=prestable)
    sesion.add(tipo_bien)
    sesion.flush()
    crear_predeterminadas(sesion, tipo_bien.id)
    registrar_auditoria(sesion, actor, "TIPO_BIEN_CREADO", "TipoDeBien", tipo_bien.id)
    return tipo_bien


def editar_tipo_bien(
    sesion: Session, tipo_id: int, nombre: str | None, prestable: bool | None, actor: Persona
) -> TipoBien:
    tipo = sesion.scalar(select(TipoBien).where(TipoBien.id == tipo_id).with_for_update())
    if tipo is None:
        raise ErrorCasoUso(404, "Tipo de bien no encontrado")
    nombre = tipo.nombre if nombre is None else nombre
    prestable = tipo.prestable if prestable is None else prestable
    if (tipo.nombre, tipo.prestable) != (nombre, prestable):
        anterior = {"nombre": tipo.nombre, "prestable": tipo.prestable}
        tipo.nombre, tipo.prestable = nombre, prestable
        registrar_auditoria(
            sesion,
            actor,
            "TIPO_BIEN_EDITADO",
            "TipoDeBien",
            tipo.id,
            {"anterior": anterior, "nuevo": {"nombre": nombre, "prestable": prestable}},
        )
    return tipo


def crear_ficha(sesion: Session, datos: AltaFichaBien, actor: Persona) -> FichaBien:
    categoria = sesion.scalar(
        select(Categoria).where(Categoria.id == datos.categoria_id).with_for_update()
    )
    if categoria is None or not categoria.activo or not categoria.tipo_bien.activo:
        raise ErrorCasoUso(404, "Categoría o tipo de bien no encontrado o inactivo")
    if actor.solicitante is None:
        raise ErrorCasoUso(409, "El responsable no tiene un registro de solicitante")
    bien = FichaBien(
        bien=Bien(
            categoria_id=categoria.id,
            nombre=datos.nombre,
            descripcion=datos.descripcion,
            caracteristicas=datos.caracteristicas,
        ),
        solicitante_id=actor.solicitante.id,
    )
    existentes = set(
        sesion.scalars(
            select(CaracteristicaDelBien.nombre_caracteristica).where(
                CaracteristicaDelBien.id_categoria == categoria.id
            )
        )
    )
    for nombre in datos.caracteristicas:
        if not nombre.strip() or len(nombre) > 100:
            raise ErrorCasoUso(
                422, "El nombre de cada característica debe tener de 1 a 100 caracteres"
            )
        if nombre not in existentes:
            sesion.add(
                CaracteristicaDelBien(id_categoria=categoria.id, nombre_caracteristica=nombre)
            )
    sesion.add(bien)
    sesion.flush()
    registrar_auditoria(sesion, actor, "FICHA_BIEN_CREADA", "FichaDeBien", bien.id)
    return bien


def crear_unidad(sesion: Session, datos: AltaUnidad, actor: Persona) -> UnidadFisica:
    bien = sesion.get(FichaBien, datos.ficha_id)
    if (
        bien is None
        or not bien.activo
        or not bien.bien.categoria.activo
        or not bien.bien.categoria.tipo_bien.activo
    ):
        raise ErrorCasoUso(404, "Ficha de bien no encontrada o inactiva")
    if sesion.scalar(select(UnidadFisica.id).where(UnidadFisica.ficha_id == bien.id)):
        raise ErrorCasoUso(409, "La ficha ya tiene una unidad física; registra una ficha nueva")
    if (
        sesion.scalar(
            select(UnidadFisica.id).where(UnidadFisica.codigo_inventario == datos.codigo_inventario)
        )
        is not None
    ):
        raise ErrorCasoUso(409, "Ese código de inventario ya está registrado. Usa otro código.")
    numero_serie = datos.numero_serie
    if numero_serie.lower() in SERIES_SIN_ASIGNAR:
        numero_serie = generar_numero_serie()
    if (
        sesion.scalar(select(UnidadFisica.id).where(CLAVE_NUMERO_SERIE == func.lower(numero_serie)))
        is not None
    ):
        raise ErrorCasoUso(409, "Ese número de serie ya está registrado. Usa otra serie.")
    unidad = UnidadFisica(
        ficha_id=bien.id,
        codigo_inventario=datos.codigo_inventario,
        numero_serie=numero_serie,
        ubicacion=datos.ubicacion,
        custodia=datos.custodia,
        condicion=datos.condicion,
        accesorios=datos.accesorios,
        fecha_adquisicion=datos.fecha_adquisicion,
    )
    sesion.add(unidad)
    sesion.flush()
    sesion.add(UbicacionDelBien(id_unidad_fisica=unidad.id, ubicacion=unidad.ubicacion))
    registrar_auditoria(sesion, actor, "UNIDAD_FISICA_CREADA", "UnidadFisica", unidad.id)
    return unidad


def registrar_bien(sesion: Session, datos: AltaBienInventario, actor: Persona) -> UnidadFisica:
    ficha = crear_ficha(sesion, datos.bien, actor)
    return crear_unidad(sesion, AltaUnidad(ficha_id=ficha.id, **datos.unidad.model_dump()), actor)


def cambiar_estado(
    sesion: Session, unidad_id: int, datos: CambioEstadoUnidad, actor: Persona
) -> UnidadFisica:
    unidad = bloquear_unidad(sesion, unidad_id)
    if (
        unidad.estado in (EstadoUnidad.PRESTADA, EstadoUnidad.BAJA)
        or datos.estado == EstadoUnidad.PRESTADA
    ):
        raise ErrorCasoUso(409, "La unidad prestada o de baja no admite este cambio")
    asegurar_unidad_sin_prestamo(sesion, unidad.id)
    if datos.estado == unidad.estado:
        return unidad
    if (
        datos.estado != EstadoUnidad.DISPONIBLE
        and sesion.scalar(
            select(Reserva.id)
            .where(
                Reserva.unidad_id == unidad.id,
                Reserva.estado == EstadoReserva.CONFIRMADA,
                Reserva.fin > ahora(),
            )
            .limit(1)
        )
        is not None
    ):
        raise ErrorCasoUso(409, "Resuelve primero las reservas confirmadas de esta unidad")
    anterior = unidad.estado.value
    unidad.estado = datos.estado
    registrar_auditoria(
        sesion,
        actor,
        "UNIDAD_ESTADO_CAMBIADO",
        "UnidadFisica",
        unidad.id,
        {"anterior": anterior, "nuevo": datos.estado.value, "motivo": datos.motivo},
    )
    return unidad


def _validar_busqueda(sesion: Session, actor: Persona) -> None:
    validar_acceso(actor)
    assert actor.solicitante is not None
    if tiene_bloqueo(sesion, actor.solicitante.id):
        raise ErrorCasoUso(403, "Tienes un bloqueo de reservas activo. Consulta Mis sanciones.")


def _unidades_candidatas(
    sesion: Session, texto: str | None, ficha_id: int | None
) -> Iterator[UnidadFisica]:
    consulta = (
        select(UnidadFisica)
        .options(
            joinedload(UnidadFisica.ficha)
            .joinedload(FichaBien.bien)
            .joinedload(Bien.categoria)
            .joinedload(Categoria.tipo_bien)
        )
        .join(FichaBien)
        .join(Bien)
        .where(UnidadFisica.estado == EstadoUnidad.DISPONIBLE)
        .order_by(UnidadFisica.codigo_inventario)
    )
    if texto:
        termino = f"%{texto}%"
        consulta = consulta.where(
            or_(UnidadFisica.codigo_inventario.ilike(termino), Bien.nombre.ilike(termino))
        )
    if ficha_id is not None:
        ficha = sesion.get(FichaBien, ficha_id)
        if ficha is None:
            raise ErrorCasoUso(404, "Bien no encontrado en el catálogo")
        consulta = consulta.where(
            Bien.categoria_id == ficha.categoria_id,
            func.lower(func.trim(Bien.nombre)) == func.lower(func.trim(ficha.nombre)),
        )
    yield from sesion.scalars(consulta).yield_per(50)


def _unidades_reservables(
    sesion: Session,
    actor: Persona,
    unidades: Iterable[UnidadFisica],
    inicio: datetime,
    fin: datetime,
    impedimentos: set[tuple[int, str]],
) -> Iterator[tuple[UnidadFisica, LimitesReserva]]:
    for unidad in unidades:
        try:
            regla = validar_reserva(sesion, actor, unidad, inicio, fin)
        except ErrorCasoUso as error:
            if error.status_code >= 500:
                raise
            impedimentos.add((error.status_code, error.detail))
            continue
        yield (
            unidad,
            LimitesReserva(maximo_unidades=regla["max_units"], maximo_dias=regla["max_duration"]),
        )


def _explicar_impedimento(impedimentos: set[tuple[int, str]]) -> None:
    if len(impedimentos) == 1:
        codigo, detalle = next(iter(impedimentos))
        raise ErrorCasoUso(codigo, detalle)


def disponibles(
    sesion: Session,
    actor: Persona,
    inicio: datetime,
    fin: datetime,
    texto: str | None,
    ficha_id: int | None = None,
) -> list[UnidadDisponibleSalida]:
    _validar_busqueda(sesion, actor)
    inicio, fin = validar_intervalo_solicitud(actor.rol, inicio, fin, ahora())
    unidades = _unidades_candidatas(sesion, texto, ficha_id)
    resultado = []
    impedimentos: set[tuple[int, str]] = set()
    for unidad, limites in _unidades_reservables(
        sesion, actor, unidades, inicio, fin, impedimentos
    ):
        resultado.append(
            UnidadDisponibleSalida(
                **UnidadPublicaSalida.model_validate(unidad).model_dump(), limites_reserva=limites
            )
        )
        if len(resultado) == 100:
            break
    if ficha_id is not None and not resultado:
        _explicar_impedimento(impedimentos)
        if not impedimentos:
            raise ErrorCasoUso(409, "El bien no tiene ejemplares disponibles en inventario")
    return resultado


def horarios_disponibles(
    sesion: Session, actor: Persona, dia: date, minutos: int, ficha_id: int
) -> list[TurnoReserva]:
    _validar_busqueda(sesion, actor)
    momento = ahora()
    _, minimo = politica_anticipacion(momento)
    if dia < momento.astimezone(ZONA_LIMA).date():
        raise ErrorCasoUso(422, "Elige hoy o un día posterior en Lima")
    inicio = datetime.combine(dia, APERTURA, ZONA_LIMA)
    validar_horario_laboral(inicio, "Día")
    cierre = datetime.combine(dia, CIERRE, ZONA_LIMA)
    duracion = timedelta(minutes=minutos)
    paso = timedelta(minutes=30)
    unidades = list(_unidades_candidatas(sesion, None, ficha_id))
    if not unidades:
        raise ErrorCasoUso(409, "El bien no tiene ejemplares disponibles en inventario")
    resultado = []
    impedimentos: set[tuple[int, str]] = set()
    while inicio + duracion <= cierre:
        fin = inicio + duracion
        if inicio >= minimo and next(
            _unidades_reservables(sesion, actor, unidades, inicio, fin, impedimentos), None
        ):
            resultado.append(TurnoReserva(inicio=inicio, fin=fin))
        inicio += paso
    if not resultado:
        _explicar_impedimento(impedimentos)
    return resultado
