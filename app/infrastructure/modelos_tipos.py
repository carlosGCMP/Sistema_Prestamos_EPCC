from __future__ import annotations

import json
from datetime import UTC, date, datetime
from decimal import Decimal
from enum import StrEnum
from typing import Any

from sqlalchemy import (
    JSON, BigInteger, Boolean, CheckConstraint, Date, DateTime, Enum, ForeignKey,
    Identity, Index, Integer, Numeric, String, Text, TypeDecorator,
    UniqueConstraint, case, func, select, text,
)
from sqlalchemy.ext.hybrid import hybrid_property
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql.elements import ColumnElement

from app.core.reglas import clasificar_reserva
from app.infrastructure.database import Base

# SQLite necesita INTEGER para autoincrementar durante las pruebas; PostgreSQL usa BIGINT.
IDENTIFICADOR = BigInteger().with_variant(Integer, "sqlite")


class Role(StrEnum):
    STUDENT = "ESTUDIANTE"
    TEACHER = "DOCENTE"
    ADMINISTRATIVE = "PERSONAL_ADMINISTRATIVO"
    INVENTORY_ADMIN = "ADMIN_INVENTARIO"  # Compatibilidad con procesos históricos.

class PersonState(StrEnum):
    ACTIVE = "ACTIVA"
    INACTIVE = "INACTIVA"

class UnitState(StrEnum):
    AVAILABLE = "DISPONIBLE"
    LOANED = "PRESTADA"
    MAINTENANCE = "MANTENIMIENTO"
    RETIRED = "BAJA"

class ReservationState(StrEnum):
    PENDING = "PENDIENTE"
    CONFIRMED = "CONFIRMADA"
    REJECTED = "RECHAZADA"
    CANCELLED = "CANCELADA"
    FULFILLED = "ATENDIDA"
    EXPIRED = "VENCIDA"

class LoanState(StrEnum):
    ACTIVE = "ACTIVO"
    OVERDUE = "VENCIDO"
    RETURNED = "DEVUELTO"
    LOST = "CERRADO_POR_PERDIDA"

class UseMode(StrEnum):
    ON_SITE = "EN_SITIO"
    TAKE_HOME = "RETIRO"

class TimeUnit(StrEnum):
    HOURS = "HORAS"
    DAYS = "DIAS"

def enum_type(enum_class: type[StrEnum], name: str) -> Enum:
    """Estados legibles almacenados como VARCHAR con una restricción CHECK."""
    return Enum(
        enum_class,
        name=name,
        native_enum=False,
        create_constraint=True,
        values_callable=lambda items: [item.value for item in items],
    )

class UTCDateTime(TypeDecorator[datetime]):
    """Guarda instantes UTC y conserva la zona horaria también en las pruebas."""

    impl = DateTime
    cache_ok = True

    def load_dialect_impl(self, dialect):  # type: ignore[no-untyped-def]
        return dialect.type_descriptor(DateTime(timezone=True))

    def process_bind_param(self, value: datetime | None, dialect):  # type: ignore[no-untyped-def]
        if value is None:
            return None
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("Los instantes deben incluir zona horaria")
        return value.astimezone(UTC)

    def process_result_value(self, value: datetime | None, dialect):  # type: ignore[no-untyped-def]
        if value is None:
            return None
        return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)
