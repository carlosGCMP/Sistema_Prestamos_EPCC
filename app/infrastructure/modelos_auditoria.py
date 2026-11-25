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

class AuditEvent(Base):
    __tablename__ = "registro_auditoria"
    id: Mapped[int] = mapped_column("id_registro", IDENTIFICADOR, Identity(), primary_key=True)
    actor_id: Mapped[int | None] = mapped_column("id_cuenta", ForeignKey("cuenta.id_cuenta"))
    event_type_id: Mapped[int] = mapped_column(
        "id_tipo_evento", ForeignKey("tipo_de_evento.id_tipo_evento")
    )
    actor_type: Mapped[str] = mapped_column("tipo_actor", String(30))
    action: Mapped[str] = mapped_column("accion", String(100))
    entity_type: Mapped[str] = mapped_column("tipo_entidad", String(80))
    entity_id: Mapped[str] = mapped_column("id_entidad", String(30))
    result: Mapped[str] = mapped_column("resultado", String(30), default="OK")
    description: Mapped[str] = mapped_column("descripcion", Text, default="{}")
    occurred_at: Mapped[datetime] = mapped_column("fecha", UTCDateTime(), server_default=func.now())

    @property
    def details(self) -> dict[str, Any]:
        try:
            valor = json.loads(self.description)
        except ValueError:
            return {"descripcion": self.description}
        return dict(valor) if isinstance(valor, dict) else {"descripcion": valor}

    @details.setter
    def details(self, valor: dict[str, Any]) -> None:
        self.description = json.dumps(valor, ensure_ascii=False)
