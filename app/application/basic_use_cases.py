"""Importaciones compatibles para consumidores de los casos de uso anteriores."""

from app.application.catalogo import crear_categoria as new_category
from app.application.catalogo import crear_ficha as new_item
from app.application.catalogo import crear_tipo_bien as new_item_type
from app.application.catalogo import crear_unidad as new_unit
from app.application.comun import ErrorCasoUso as UseCaseError
from app.application.comun import registrar_auditoria as audit
from app.application.reservas import cancelar_reserva as cancel_reservation
from app.application.reservas import decidir_reserva as decide_reservation
from app.application.reservas import solicitar_reserva as create_reservation
from app.application.usuarios import crear_persona as create_person

__all__ = [
    "UseCaseError",
    "audit",
    "cancel_reservation",
    "create_person",
    "create_reservation",
    "decide_reservation",
    "new_category",
    "new_item",
    "new_item_type",
    "new_unit",
]
