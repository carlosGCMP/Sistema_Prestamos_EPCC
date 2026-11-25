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

class LoanPolicy(Base):
    __tablename__ = "politicas_del_prestamo"
    __table_args__ = (
        UniqueConstraint(
            "id_tipo_bien", "tipo_solicitante", "numero_version", name="uq_version_politica"
        ),
        CheckConstraint(
            "cantidad_maxima_bienes >= 1 AND tiempo_maximo_prestamo > 0 "
            "AND cantidad_maxima_prorrogas >= 0",
            name="ck_limites_politica",
        ),
    )
    id: Mapped[int] = mapped_column("id_politica", IDENTIFICADOR, Identity(), primary_key=True)
    name: Mapped[str] = mapped_column("nombre_politica", String(120))
    role: Mapped[Role | None] = mapped_column("tipo_solicitante", enum_type(Role, "rol_politica"))
    item_type_id: Mapped[int | None] = mapped_column(
        "id_tipo_bien", ForeignKey("tipo_de_bien.id_tipo_bien")
    )
    version: Mapped[int] = mapped_column("numero_version", Integer, default=1)
    max_units: Mapped[int] = mapped_column("cantidad_maxima_bienes", Integer)
    max_duration: Mapped[int] = mapped_column("tiempo_maximo_prestamo", Integer)
    max_extension: Mapped[int] = mapped_column("tiempo_maximo_prorroga", Integer, default=0)
    duration_unit: Mapped[TimeUnit] = mapped_column(
        "unidad_tiempo", enum_type(TimeUnit, "unidad_tiempo")
    )
    allowed_modes: Mapped[list[str]] = mapped_column("modalidades_permitidas", JSON, default=list)
    requires_academic_eligibility: Mapped[bool] = mapped_column(
        "requiere_vigencia_academica", Boolean, default=False
    )
    guarantee_required: Mapped[bool] = mapped_column("requiere_garantia", Boolean, default=False)
    allows_renewal: Mapped[bool] = mapped_column("permite_prorroga", Boolean, default=False)
    max_renewals: Mapped[int] = mapped_column("cantidad_maxima_prorrogas", Integer, default=0)
    late_grace_minutes: Mapped[int] = mapped_column("tolerancia_minutos", Integer, default=0)
    fine_per_day: Mapped[Decimal] = mapped_column("multa_diaria", Numeric(10, 2), default=0)
    valid_from: Mapped[datetime] = mapped_column("vigencia_inicio", UTCDateTime())
    valid_until: Mapped[datetime | None] = mapped_column("vigencia_fin", UTCDateTime())
    active: Mapped[bool] = mapped_column("activo", Boolean, default=True)
