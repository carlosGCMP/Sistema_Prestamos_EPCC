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

class ItemType(Base):
    __tablename__ = "tipo_de_bien"
    id: Mapped[int] = mapped_column("id_tipo_bien", IDENTIFICADOR, Identity(), primary_key=True)
    name: Mapped[str] = mapped_column("nombre_tipo_bien", String(100), unique=True)
    lendable: Mapped[bool] = mapped_column("prestable", Boolean, default=True)
    active: Mapped[bool] = mapped_column("activo", Boolean, default=True)
    categories: Mapped[list[Category]] = relationship(back_populates="item_type")

class Category(Base):
    __tablename__ = "categoria_del_bien"
    __table_args__ = (
        UniqueConstraint("id_tipo_bien", "nombre_categoria", name="uq_categoria_tipo"),
    )
    id: Mapped[int] = mapped_column("id_categoria", IDENTIFICADOR, Identity(), primary_key=True)
    item_type_id: Mapped[int] = mapped_column(
        "id_tipo_bien", ForeignKey("tipo_de_bien.id_tipo_bien")
    )
    name: Mapped[str] = mapped_column("nombre_categoria", String(100))
    description: Mapped[str | None] = mapped_column("descripcion", Text)
    active: Mapped[bool] = mapped_column("activo", Boolean, default=True)
    item_type: Mapped[ItemType] = relationship(back_populates="categories")

class Bien(Base):
    __tablename__ = "bien"
    id: Mapped[int] = mapped_column("id_bien", IDENTIFICADOR, Identity(), primary_key=True)
    category_id: Mapped[int] = mapped_column(
        "id_categoria", ForeignKey("categoria_del_bien.id_categoria", name="fk_bien_categoria")
    )
    name: Mapped[str] = mapped_column("nombre_bien", String(150))
    description: Mapped[str | None] = mapped_column("descripcion", Text)
    attributes: Mapped[dict[str, Any]] = mapped_column("caracteristicas", JSON, default=dict)
    category: Mapped[Category] = relationship()

class ItemCard(Base):
    __tablename__ = "ficha_de_bien"
    id: Mapped[int] = mapped_column("id_ficha", IDENTIFICADOR, Identity(), primary_key=True)
    bien_id: Mapped[int] = mapped_column("id_bien", ForeignKey("bien.id_bien"), unique=True)
    applicant_id: Mapped[int] = mapped_column(
        "id_solicitante", ForeignKey("solicitante.id_solicitante")
    )
    created_at: Mapped[datetime] = mapped_column(
        "fecha_registro", UTCDateTime(), server_default=func.now()
    )
    active: Mapped[bool] = mapped_column("activo", Boolean, default=True)
    bien: Mapped[Bien] = relationship()
    units: Mapped[list[PhysicalUnit]] = relationship(back_populates="item_card")

    @hybrid_property
    def name(self) -> str:
        return self.bien.name

    @name.inplace.expression
    @classmethod
    def _nombre_bien(cls) -> ColumnElement[str]:
        return select(Bien.name).where(Bien.id == cls.bien_id).scalar_subquery()

    @property
    def description(self) -> str | None:
        return self.bien.description

    @property
    def attributes(self) -> dict[str, Any]:
        return self.bien.attributes

    @property
    def category_id(self) -> int:
        return self.bien.category_id

    @property
    def item_type_id(self) -> int:
        return self.bien.category.item_type_id

class PhysicalUnit(Base):
    __tablename__ = "unidad_fisica"
    id: Mapped[int] = mapped_column("id_unidad_fisica", IDENTIFICADOR, Identity(), primary_key=True)
    item_card_id: Mapped[int] = mapped_column(
        "id_ficha", ForeignKey("ficha_de_bien.id_ficha"), unique=True
    )
    inventory_code: Mapped[str] = mapped_column("codigo_inventario", String(50), unique=True)
    serial_number: Mapped[str] = mapped_column("numero_serie", String(100))
    location: Mapped[str] = mapped_column("ubicacion_actual", String(100))
    custody: Mapped[str] = mapped_column("responsable_custodia", String(150))
    condition: Mapped[str] = mapped_column("condicion", String(100))
    accessories: Mapped[list[str]] = mapped_column("accesorios", JSON, default=list)
    acquisition_date: Mapped[date | None] = mapped_column("fecha_adquisicion", Date)
    state: Mapped[UnitState] = mapped_column(
        "estado", enum_type(UnitState, "estado_unidad"), default=UnitState.AVAILABLE
    )
    created_at: Mapped[datetime] = mapped_column(
        "fecha_registro", UTCDateTime(), server_default=func.now()
    )
    item_card: Mapped[ItemCard] = relationship(back_populates="units")

    @property
    def item_name(self) -> str:
        return self.item_card.bien.name

    @property
    def item_type_id(self) -> int:
        return self.item_card.bien.category.item_type_id
