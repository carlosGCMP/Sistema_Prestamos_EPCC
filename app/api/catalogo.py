"""Catálogo, inventario y disponibilidad."""

from datetime import date, datetime

from fastapi import APIRouter, Query
from sqlalchemy import or_, select
from sqlalchemy.orm import joinedload

from app.application import catalogo
from app.application.catalogo import crear_categoria, crear_ficha, crear_tipo_bien, crear_unidad
from app.application.comun import MINUTOS_JORNADA
from app.application.esquemas import (
    AltaBienInventario,
    AltaCategoria,
    AltaFichaBien,
    AltaTipoBien,
    AltaUnidad,
    CambioEstadoUnidad,
    CategoriaSalida,
    EdicionTipoBien,
    FichaBienSalida,
    Identificador,
    TipoBienSalida,
    TurnoReserva,
    UnidadDisponibleSalida,
    UnidadPublicaSalida,
    UnidadSalida,
)
from app.core.reglas import MINUTOS_MINIMOS_RESERVA
from app.core.seguridad import ActorAdministrador, ActorAutenticado, SesionPeticion
from app.infrastructure.modelos import (
    Bien,
    Categoria,
    EstadoUnidad,
    FichaBien,
    TipoBien,
    UnidadFisica,
)

router = APIRouter()


@router.post(
    "/inventory/categories",
    response_model=CategoriaSalida,
    status_code=201,
    tags=["catálogo"],
    operation_id="create_category_inventory_categories_post",
)
def registrar_categoria(
    datos: AltaCategoria, actor: ActorAdministrador, sesion: SesionPeticion
) -> Categoria:
    return crear_categoria(sesion, datos.nombre, datos.descripcion, actor, datos.tipo_bien_id)


@router.get(
    "/inventory/categories",
    response_model=list[CategoriaSalida],
    tags=["catálogo"],
    operation_id="list_categories_inventory_categories_get",
)
def listar_categorias(_actor: ActorAutenticado, sesion: SesionPeticion) -> list[Categoria]:
    return list(sesion.scalars(select(Categoria).order_by(Categoria.nombre)).all())


@router.post(
    "/inventory/types",
    response_model=TipoBienSalida,
    status_code=201,
    tags=["catálogo"],
    operation_id="create_type_inventory_types_post",
)
def registrar_tipo(
    datos: AltaTipoBien, actor: ActorAdministrador, sesion: SesionPeticion
) -> TipoBien:
    return crear_tipo_bien(sesion, datos.nombre, datos.prestable, actor)


@router.get(
    "/inventory/types",
    response_model=list[TipoBienSalida],
    tags=["catálogo"],
    operation_id="list_types_inventory_types_get",
)
def listar_tipos(_actor: ActorAutenticado, sesion: SesionPeticion) -> list[TipoBien]:
    return list(sesion.scalars(select(TipoBien).order_by(TipoBien.nombre)).all())


@router.patch("/inventory/types/{type_id}", response_model=TipoBienSalida, tags=["catálogo"])
def modificar_tipo(
    type_id: Identificador,
    datos: EdicionTipoBien,
    actor: ActorAdministrador,
    sesion: SesionPeticion,
) -> TipoBien:
    return catalogo.editar_tipo_bien(sesion, type_id, datos.nombre, datos.prestable, actor)


@router.post(
    "/inventory/items",
    response_model=FichaBienSalida,
    status_code=201,
    tags=["catálogo"],
    operation_id="create_item_inventory_items_post",
)
def registrar_ficha(
    datos: AltaFichaBien, actor: ActorAdministrador, sesion: SesionPeticion
) -> FichaBien:
    return crear_ficha(sesion, datos, actor)


@router.get(
    "/inventory/items",
    response_model=list[FichaBienSalida],
    tags=["catálogo"],
    operation_id="list_items_inventory_items_get",
)
def listar_fichas(
    _actor: ActorAutenticado, sesion: SesionPeticion, without_unit: bool = False
) -> list[FichaBien]:
    consulta = (
        select(FichaBien)
        .join(Bien)
        .join(Categoria)
        .join(TipoBien)
        .where(FichaBien.activo, Categoria.activo, TipoBien.activo)
    )
    if without_unit:
        consulta = consulta.where(~FichaBien.unidades.any())
    return list(sesion.scalars(consulta.order_by(Bien.nombre)))


@router.post(
    "/inventory/units",
    response_model=UnidadSalida,
    status_code=201,
    tags=["inventario"],
    operation_id="create_unit_inventory_units_post",
)
def registrar_unidad(
    datos: AltaUnidad, actor: ActorAdministrador, sesion: SesionPeticion
) -> UnidadFisica:
    return crear_unidad(sesion, datos, actor)


@router.get(
    "/inventory/units",
    response_model=list[UnidadSalida | UnidadPublicaSalida],
    tags=["inventario"],
    operation_id="list_units_inventory_units_get",
)
def listar_unidades(
    actor: ActorAutenticado,
    sesion: SesionPeticion,
    search: str | None = Query(default=None, min_length=1, max_length=100),
    state: EstadoUnidad | None = None,
    item_type_id: Identificador | None = None,
    active_only: bool = False,
    limit: int = Query(default=100, ge=1, le=500),
) -> list[UnidadPublicaSalida]:
    consulta = select(UnidadFisica).options(
        joinedload(UnidadFisica.ficha).joinedload(FichaBien.bien).joinedload(Bien.categoria)
    )
    if search or item_type_id is not None or active_only:
        consulta = consulta.join(FichaBien).join(Bien)
    if search:
        texto = f"%{search.strip()}%"
        consulta = consulta.where(
            or_(UnidadFisica.codigo_inventario.ilike(texto), Bien.nombre.ilike(texto))
        )
    if state is not None:
        consulta = consulta.where(UnidadFisica.estado == state)
    if item_type_id is not None or active_only:
        consulta = consulta.join(Categoria)
    if item_type_id is not None:
        consulta = consulta.where(Categoria.tipo_bien_id == item_type_id)
    if active_only:
        consulta = consulta.join(TipoBien).where(
            FichaBien.activo, Categoria.activo, TipoBien.activo
        )
    esquema = UnidadSalida if actor.es_admin else UnidadPublicaSalida
    return [
        esquema.model_validate(unidad)
        for unidad in sesion.scalars(consulta.order_by(UnidadFisica.codigo_inventario).limit(limit))
    ]


@router.post(
    "/inventory/register",
    response_model=UnidadSalida,
    status_code=201,
    tags=["inventario"],
    operation_id="register_item_inventory_register_post",
)
def registrar_bien(
    datos: AltaBienInventario, actor: ActorAdministrador, sesion: SesionPeticion
) -> UnidadFisica:
    return catalogo.registrar_bien(sesion, datos, actor)


@router.get(
    "/inventory/availability",
    response_model=list[UnidadDisponibleSalida],
    tags=["inventario"],
    operation_id="availability_inventory_availability_get",
)
def consultar_disponibilidad(
    starts_at: datetime,
    ends_at: datetime,
    actor: ActorAutenticado,
    sesion: SesionPeticion,
    search: str | None = Query(default=None, max_length=100),
    item_card_id: Identificador | None = None,
) -> list[UnidadDisponibleSalida]:
    return catalogo.disponibles(sesion, actor, starts_at, ends_at, search, item_card_id)


@router.get(
    "/inventory/availability/slots",
    response_model=list[TurnoReserva],
    tags=["inventario"],
    operation_id="availability_slots_inventory_availability_slots_get",
)
def consultar_turnos(
    day: date,
    item_card_id: Identificador,
    actor: ActorAutenticado,
    sesion: SesionPeticion,
    minutes: int = Query(ge=MINUTOS_MINIMOS_RESERVA, le=MINUTOS_JORNADA),
) -> list[TurnoReserva]:
    return catalogo.horarios_disponibles(sesion, actor, day, minutes, item_card_id)


@router.patch(
    "/inventory/units/{unit_id}/state",
    response_model=UnidadSalida,
    tags=["inventario"],
    operation_id="change_unit_state_inventory_units__unit_id__state_patch",
)
def cambiar_estado_unidad(
    unit_id: Identificador,
    datos: CambioEstadoUnidad,
    actor: ActorAdministrador,
    sesion: SesionPeticion,
) -> UnidadFisica:
    return catalogo.cambiar_estado(sesion, unit_id, datos, actor)
