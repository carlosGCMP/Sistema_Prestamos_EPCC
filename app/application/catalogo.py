"""Altas de tipos, categorías, fichas y unidades físicas."""

from collections.abc import Iterable, Iterator
from datetime import date, datetime, timedelta

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.application.comun import (
    APERTURA,
    CIERRE,
    ZONA_LIMA,
    UseCaseError,
    ahora,
    audit,
    bloquear_unidad,
    validar_horario_laboral,
)
from app.application.politicas import (
    politica_anticipacion,
    validar_acceso,
    validar_intervalo_solicitud,
    validar_reserva,
)
from app.application.sanciones import tiene_bloqueo
from app.application.schemas import (
    InventoryRegistration,
    ItemCreate,
    ReservationSlot,
    UnitCreate,
    UnitDisposition,
)
from app.infrastructure.modelos_sql import CaracteristicaDelBien, UbicacionDelBien
from app.infrastructure.models import (
    Bien,
    Category,
    ItemCard,
    ItemType,
    Person,
    PhysicalUnit,
    Reservation,
    ReservationState,
    UnitState,
)
from app.infrastructure.semillas_politicas import crear_predeterminadas


def new_category(
    session: Session, name: str, description: str | None, actor: Person, item_type_id: int
) -> Category:
    tipo = session.get(ItemType, item_type_id)
    if tipo is None or not tipo.active:
        raise UseCaseError(404, "Tipo de bien no encontrado o inactivo")
    category = Category(name=name, description=description, item_type_id=tipo.id)
    session.add(category)
    session.flush()
    audit(session, actor, "CATEGORIA_CREADA", "CategoriaDelBien", category.id)
    return category


def new_item_type(session: Session, name: str, lendable: bool, actor: Person) -> ItemType:
    item_type = ItemType(name=name, lendable=lendable)
    session.add(item_type)
    session.flush()
    crear_predeterminadas(session, item_type.id)
    audit(session, actor, "TIPO_BIEN_CREADO", "TipoDeBien", item_type.id)
    return item_type


def new_item(session: Session, data: ItemCreate, actor: Person) -> ItemCard:
    categoria = session.scalar(
        select(Category).where(Category.id == data.category_id).with_for_update()
    )
    if categoria is None or not categoria.active or not categoria.item_type.active:
        raise UseCaseError(404, "Categoría o tipo de bien no encontrado o inactivo")
    if actor.applicant is None:
        raise UseCaseError(409, "El responsable no tiene un registro de solicitante")
    item = ItemCard(
        bien=Bien(
            category_id=categoria.id,
            name=data.name,
            description=data.description,
            attributes=data.attributes,
        ),
        applicant_id=actor.applicant.id,
    )
    existentes = set(
        session.scalars(
            select(CaracteristicaDelBien.nombre_caracteristica).where(
                CaracteristicaDelBien.id_categoria == categoria.id
            )
        )
    )
    for nombre in data.attributes:
        if not nombre.strip() or len(nombre) > 100:
            raise UseCaseError(
                422, "El nombre de cada característica debe tener de 1 a 100 caracteres"
            )
        if nombre not in existentes:
            session.add(
                CaracteristicaDelBien(id_categoria=categoria.id, nombre_caracteristica=nombre)
            )
    session.add(item)
    session.flush()
    audit(session, actor, "FICHA_BIEN_CREADA", "FichaDeBien", item.id)
    return item


def new_unit(session: Session, data: UnitCreate, actor: Person) -> PhysicalUnit:
    item = session.get(ItemCard, data.item_card_id)
    if item is None or not item.active:
        raise UseCaseError(404, "Ficha de bien no encontrada o inactiva")
    if session.scalar(select(PhysicalUnit.id).where(PhysicalUnit.item_card_id == item.id)):
        raise UseCaseError(409, "La ficha ya tiene una unidad física; registra una ficha nueva")
    if (
        session.scalar(
            select(PhysicalUnit.id).where(PhysicalUnit.inventory_code == data.inventory_code)
        )
        is not None
    ):
        raise UseCaseError(409, "Ese código de inventario ya está registrado. Usa otro código.")
    unit = PhysicalUnit(
        item_card_id=item.id,
        inventory_code=data.inventory_code,
        serial_number=data.serial_number,
        location=data.location,
        custody=data.custody,
        condition=data.condition,
        accessories=data.accessories,
        acquisition_date=data.acquisition_date,
    )
    session.add(unit)
    session.flush()
    session.add(UbicacionDelBien(id_unidad_fisica=unit.id, ubicacion=unit.location))
    audit(session, actor, "UNIDAD_FISICA_CREADA", "UnidadFisica", unit.id)
    return unit


def registrar_bien(session: Session, datos: InventoryRegistration, actor: Person) -> PhysicalUnit:
    ficha = new_item(session, datos.item, actor)
    return new_unit(session, UnitCreate(item_card_id=ficha.id, **datos.unit.model_dump()), actor)


def cambiar_estado(
    session: Session, unidad_id: int, datos: UnitDisposition, actor: Person
) -> PhysicalUnit:
    unidad = bloquear_unidad(session, unidad_id)
    if unidad.state in (UnitState.LOANED, UnitState.RETIRED) or datos.state == UnitState.LOANED:
        raise UseCaseError(409, "La unidad prestada o de baja no admite este cambio")
    if datos.state == unidad.state:
        return unidad
    if (
        datos.state != UnitState.AVAILABLE
        and session.scalar(
            select(Reservation.id)
            .where(
                Reservation.unit_id == unidad.id,
                Reservation.state == ReservationState.CONFIRMED,
                Reservation.ends_at > ahora(),
            )
            .limit(1)
        )
        is not None
    ):
        raise UseCaseError(409, "Resuelve primero las reservas confirmadas de esta unidad")
    anterior = unidad.state.value
    unidad.state = datos.state
    audit(
        session,
        actor,
        "UNIDAD_ESTADO_CAMBIADO",
        "UnidadFisica",
        unidad.id,
        {"anterior": anterior, "nuevo": datos.state.value, "motivo": datos.reason},
    )
    return unidad


def _validar_busqueda(session: Session, actor: Person) -> None:
    validar_acceso(actor)
    assert actor.applicant is not None
    if tiene_bloqueo(session, actor.applicant.id):
        raise UseCaseError(403, "Tienes un bloqueo de reservas activo. Consulta Mis sanciones.")


def _unidades_candidatas(
    session: Session, texto: str | None, ficha_id: int | None
) -> Iterator[PhysicalUnit]:
    consulta = (
        select(PhysicalUnit)
        .options(
            joinedload(PhysicalUnit.item_card)
            .joinedload(ItemCard.bien)
            .joinedload(Bien.category)
            .joinedload(Category.item_type)
        )
        .join(ItemCard)
        .join(Bien)
        .where(PhysicalUnit.state == UnitState.AVAILABLE)
        .order_by(PhysicalUnit.inventory_code)
    )
    if texto:
        termino = f"%{texto}%"
        consulta = consulta.where(
            or_(PhysicalUnit.inventory_code.ilike(termino), Bien.name.ilike(termino))
        )
    if ficha_id is not None:
        ficha = session.get(ItemCard, ficha_id)
        if ficha is None:
            raise UseCaseError(404, "Bien no encontrado en el catálogo")
        consulta = consulta.where(
            Bien.category_id == ficha.category_id,
            func.lower(func.trim(Bien.name)) == func.lower(func.trim(ficha.name)),
        )
    yield from session.scalars(consulta).yield_per(50)


def _unidades_reservables(
    session: Session,
    actor: Person,
    unidades: Iterable[PhysicalUnit],
    inicio: datetime,
    fin: datetime,
    impedimentos: set[tuple[int, str]],
) -> Iterator[PhysicalUnit]:
    for unidad in unidades:
        try:
            validar_reserva(session, actor, unidad, inicio, fin)
        except UseCaseError as error:
            if error.status_code >= 500:
                raise
            impedimentos.add((error.status_code, error.detail))
            continue
        yield unidad


def _explicar_impedimento(impedimentos: set[tuple[int, str]]) -> None:
    if len(impedimentos) == 1:
        codigo, detalle = next(iter(impedimentos))
        raise UseCaseError(codigo, detalle)


def disponibles(
    session: Session,
    actor: Person,
    inicio: datetime,
    fin: datetime,
    texto: str | None,
    ficha_id: int | None = None,
) -> list[PhysicalUnit]:
    _validar_busqueda(session, actor)
    inicio, fin = validar_intervalo_solicitud(actor.role, inicio, fin, ahora())
    unidades = _unidades_candidatas(session, texto, ficha_id)
    resultado = []
    impedimentos: set[tuple[int, str]] = set()
    for unidad in _unidades_reservables(session, actor, unidades, inicio, fin, impedimentos):
        resultado.append(unidad)
        if len(resultado) == 100:
            break
    if ficha_id is not None and not resultado:
        _explicar_impedimento(impedimentos)
        if not impedimentos:
            raise UseCaseError(409, "El bien no tiene ejemplares disponibles en inventario")
    return resultado


def horarios_disponibles(
    session: Session, actor: Person, dia: date, minutos: int, ficha_id: int
) -> list[ReservationSlot]:
    _validar_busqueda(session, actor)
    momento = ahora()
    _, minimo = politica_anticipacion(momento)
    if dia < momento.astimezone(ZONA_LIMA).date():
        raise UseCaseError(422, "Elige hoy o un día posterior en Lima")
    inicio = datetime.combine(dia, APERTURA, ZONA_LIMA)
    validar_horario_laboral(inicio, "Día")
    cierre = datetime.combine(dia, CIERRE, ZONA_LIMA)
    duracion = timedelta(minutes=minutos)
    paso = timedelta(minutes=30)
    unidades = list(_unidades_candidatas(session, None, ficha_id))
    if not unidades:
        raise UseCaseError(409, "El bien no tiene ejemplares disponibles en inventario")
    resultado = []
    impedimentos: set[tuple[int, str]] = set()
    while inicio + duracion <= cierre:
        fin = inicio + duracion
        if inicio >= minimo and next(
            _unidades_reservables(session, actor, unidades, inicio, fin, impedimentos), None
        ):
            resultado.append(ReservationSlot(starts_at=inicio, ends_at=fin))
        inicio += paso
    if not resultado:
        _explicar_impedimento(impedimentos)
    return resultado
