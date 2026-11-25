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

from app.infrastructure.modelos_tipos import IDENTIFICADOR, UTCDateTime, Role, PersonState, UnitState, ReservationState, LoanState, UseMode, TimeUnit, enum_type

class Reservation(Base):
    __tablename__ = "solicitud_de_reserva"
    __table_args__ = (
        CheckConstraint("fecha_reserva < fecha_expiracion", name="ck_intervalo_solicitud"),
        Index("ix_intervalo_reserva", "id_unidad_fisica", "fecha_reserva", "fecha_expiracion"),
    )
    id: Mapped[int] = mapped_column("id_solicitud", IDENTIFICADOR, Identity(), primary_key=True)
    applicant_id: Mapped[int] = mapped_column(
        "id_solicitante", ForeignKey("solicitante.id_solicitante")
    )
    unit_id: Mapped[int] = mapped_column(
        "id_unidad_fisica", ForeignKey("unidad_fisica.id_unidad_fisica")
    )
    starts_at: Mapped[datetime] = mapped_column("fecha_reserva", UTCDateTime())
    ends_at: Mapped[datetime] = mapped_column("fecha_expiracion", UTCDateTime())
    intended_use: Mapped[str] = mapped_column("uso_previsto", String(300))
    state: Mapped[ReservationState] = mapped_column(
        "estado",
        enum_type(ReservationState, "estado_solicitud"),
        ForeignKey("estado_de_la_reserva.nombre_estado"),
        default=ReservationState.PENDING,
    )
    decision_reason: Mapped[str | None] = mapped_column("motivo_decision", Text)
    created_at: Mapped[datetime] = mapped_column(
        "fecha_solicitud", UTCDateTime(), server_default=func.now()
    )
    applicant: Mapped[Solicitante] = relationship()
    unit: Mapped[PhysicalUnit] = relationship()

    @property
    def applicant_name(self) -> str:
        """Nombre de presentación; los vínculos siguen utilizando sus identificadores."""
        return self.applicant.person.full_name

    @property
    def unit_code(self) -> str:
        return self.unit.inventory_code

    @property
    def unit_name(self) -> str:
        return self.unit.item_name

    @property
    def operational_state(self) -> str:
        return clasificar_reserva(self.state, self.starts_at, self.ends_at, datetime.now(UTC))
