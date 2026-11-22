"""Importaciones compatibles para consumidores de los casos de uso anteriores."""

from app.application.catalogo import new_category, new_item, new_item_type, new_unit
from app.application.comun import UseCaseError, audit
from app.application.reservas import cancel_reservation, create_reservation, decide_reservation
from app.application.usuarios import create_person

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
