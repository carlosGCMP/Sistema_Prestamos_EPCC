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

class Loan(Base):
    __tablename__ = "prestamo"
    __table_args__ = (
        CheckConstraint("fecha_inicio < fecha_vencimiento", name="ck_intervalo_prestamo"),
        CheckConstraint("modalidad_uso IN ('EN_SITIO', 'RETIRO')", name="ck_modalidad_uso"),
        CheckConstraint(
            "estado IN ('ACTIVO', 'VENCIDO', 'DEVUELTO', 'CERRADO_POR_PERDIDA')",
            name="ck_estado_prestamo",
        ),
        CheckConstraint(
            "destino_unidad IS NULL OR destino_unidad IN "
            "('DISPONIBLE', 'PRESTADA', 'MANTENIMIENTO', 'BAJA')",
            name="ck_destino_unidad",
        ),
        Index(
            "uq_prestamo_abierto_unidad",
            "id_unidad_fisica",
            unique=True,
            postgresql_where=text("estado IN ('ACTIVO', 'VENCIDO')"),
            sqlite_where=text("estado IN ('ACTIVO', 'VENCIDO')"),
        ),
    )
    id: Mapped[int] = mapped_column("id_prestamo", IDENTIFICADOR, Identity(), primary_key=True)
    applicant_id: Mapped[int] = mapped_column(
        "id_solicitante", ForeignKey("solicitante.id_solicitante", name="fk_prestamo_solicitante")
    )
    administrator_id: Mapped[int] = mapped_column(
        "id_administrador", ForeignKey("administrador.id_administrador", name="fk_prestamo_administrador")
    )
    unit_id: Mapped[int] = mapped_column(
        "id_unidad_fisica", ForeignKey("unidad_fisica.id_unidad_fisica", name="fk_prestamo_unidad_fisica")
    )
    origin_reservation_id: Mapped[int | None] = mapped_column(
        "id_solicitud_origen", ForeignKey("solicitud_de_reserva.id_solicitud", name="fk_prestamo_solicitud_origen"), unique=True
    )
    approval_id: Mapped[int | None] = mapped_column(
        "id_prestamo_aprobado",
        ForeignKey("prestamo_aprobado_de_reserva.id_prestamo_aprobado", name="fk_prestamo_aprobacion"),
        unique=True,
    )
    starts_at: Mapped[datetime] = mapped_column("fecha_inicio", UTCDateTime())
    due_at: Mapped[datetime] = mapped_column("fecha_vencimiento", UTCDateTime())
    use_mode: Mapped[UseMode] = mapped_column(
        "modalidad_uso",
        Enum(
            UseMode,
            name="modalidad_uso",
            native_enum=False,
            create_constraint=False,
            values_callable=lambda items: [item.value for item in items],
        ),
    )
    delivered_condition: Mapped[str] = mapped_column("condicion_entrega", String(200))
    delivered_accessories: Mapped[list[str]] = mapped_column(
        "accesorios_entregados", JSON, default=list
    )
    applied_policy: Mapped[dict[str, Any]] = mapped_column("politica_aplicada", JSON)
    state: Mapped[LoanState] = mapped_column(
        "estado",
        Enum(LoanState, name="estado_prestamo", native_enum=False, create_constraint=False,
             values_callable=lambda items: [item.value for item in items]),
        ForeignKey("estado_del_prestamo.nombre_estado", name="fk_prestamo_estado"),
        default=LoanState.ACTIVE,
    )
    returned_at: Mapped[datetime | None] = mapped_column("fecha_devolucion", UTCDateTime())
    returned_condition: Mapped[str | None] = mapped_column("condicion_devolucion", String(200))
    returned_accessories: Mapped[list[str] | None] = mapped_column("accesorios_recibidos", JSON)
    unit_disposition: Mapped[UnitState | None] = mapped_column(
        "destino_unidad",
        Enum(UnitState, name="destino_unidad", native_enum=False, create_constraint=False,
             values_callable=lambda items: [item.value for item in items]),
    )
    closed_at: Mapped[datetime | None] = mapped_column("fecha_cierre", UTCDateTime())
    closure_reason: Mapped[str | None] = mapped_column("motivo_cierre", Text)
    created_at: Mapped[datetime] = mapped_column(
        "fecha_registro", UTCDateTime(), server_default=func.now()
    )
    renewals: Mapped[list[Renewal]] = relationship(
        back_populates="loan", order_by="Renewal.sequence"
    )

class Renewal(Base):
    __tablename__ = "ampliacion_devolucion_prestamo"
    __table_args__ = (
        UniqueConstraint("id_prestamo", "numero_ampliacion", name="uq_numero_ampliacion"),
        CheckConstraint(
            "nueva_fecha_devolucion > fecha_devolucion_anterior", name="ck_fechas_ampliacion"
        ),
    )
    id: Mapped[int] = mapped_column("id_ampliacion", IDENTIFICADOR, Identity(), primary_key=True)
    loan_id: Mapped[int] = mapped_column("id_prestamo", ForeignKey("prestamo.id_prestamo"))
    sequence: Mapped[int] = mapped_column("numero_ampliacion", Integer)
    previous_due_at: Mapped[datetime] = mapped_column("fecha_devolucion_anterior", UTCDateTime())
    new_due_at: Mapped[datetime] = mapped_column("nueva_fecha_devolucion", UTCDateTime())
    administrator_id: Mapped[int] = mapped_column(
        "id_administrador", ForeignKey("administrador.id_administrador")
    )
    authorized_at: Mapped[datetime] = mapped_column(
        "fecha_ampliacion", UTCDateTime(), server_default=func.now()
    )
    notes: Mapped[str | None] = mapped_column("observaciones", Text)
    loan: Mapped[Loan] = relationship(back_populates="renewals")
