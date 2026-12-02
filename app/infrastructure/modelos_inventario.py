from __future__ import annotations

from datetime import date, datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    ForeignKey,
    Identity,
    Index,
    String,
    Text,
    UniqueConstraint,
    func,
    select,
)
from sqlalchemy.ext.hybrid import hybrid_property
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql.elements import ColumnElement

from app.infrastructure.base_datos import Base
from app.infrastructure.modelos_tipos import (
    IDENTIFICADOR,
    EstadoUnidad,
    FechaHoraUTC,
    tipo_enumerado,
)


class TipoBien(Base):
    __tablename__ = "tipo_de_bien"
    id: Mapped[int] = mapped_column("id_tipo_bien", IDENTIFICADOR, Identity(), primary_key=True)
    nombre: Mapped[str] = mapped_column("nombre_tipo_bien", String(100), unique=True)
    prestable: Mapped[bool] = mapped_column("prestable", Boolean, default=True)
    activo: Mapped[bool] = mapped_column("activo", Boolean, default=True)
    categorias: Mapped[list[Categoria]] = relationship(back_populates="tipo_bien")


class Categoria(Base):
    __tablename__ = "categoria_del_bien"
    __table_args__ = (
        UniqueConstraint("id_tipo_bien", "nombre_categoria", name="uq_categoria_tipo"),
    )
    id: Mapped[int] = mapped_column("id_categoria", IDENTIFICADOR, Identity(), primary_key=True)
    tipo_bien_id: Mapped[int] = mapped_column(
        "id_tipo_bien", ForeignKey("tipo_de_bien.id_tipo_bien")
    )
    nombre: Mapped[str] = mapped_column("nombre_categoria", String(100))
    descripcion: Mapped[str | None] = mapped_column("descripcion", Text)
    activo: Mapped[bool] = mapped_column("activo", Boolean, default=True)
    tipo_bien: Mapped[TipoBien] = relationship(back_populates="categorias")


class Bien(Base):
    __tablename__ = "bien"
    id: Mapped[int] = mapped_column("id_bien", IDENTIFICADOR, Identity(), primary_key=True)
    categoria_id: Mapped[int] = mapped_column(
        "id_categoria", ForeignKey("categoria_del_bien.id_categoria", name="fk_bien_categoria")
    )
    nombre: Mapped[str] = mapped_column("nombre_bien", String(150))
    descripcion: Mapped[str | None] = mapped_column("descripcion", Text)
    caracteristicas: Mapped[dict[str, Any]] = mapped_column("caracteristicas", JSON, default=dict)
    categoria: Mapped[Categoria] = relationship()


class FichaBien(Base):
    __tablename__ = "ficha_de_bien"
    id: Mapped[int] = mapped_column("id_ficha", IDENTIFICADOR, Identity(), primary_key=True)
    bien_id: Mapped[int] = mapped_column("id_bien", ForeignKey("bien.id_bien"), unique=True)
    solicitante_id: Mapped[int] = mapped_column(
        "id_solicitante", ForeignKey("solicitante.id_solicitante")
    )
    fecha_registro: Mapped[datetime] = mapped_column(
        "fecha_registro", FechaHoraUTC(), server_default=func.now()
    )
    activo: Mapped[bool] = mapped_column("activo", Boolean, default=True)
    bien: Mapped[Bien] = relationship()
    unidades: Mapped[list[UnidadFisica]] = relationship(back_populates="ficha")

    @hybrid_property
    def nombre(self) -> str:
        return self.bien.nombre

    @nombre.inplace.expression
    @classmethod
    def _nombre_bien(cls) -> ColumnElement[str]:
        return select(Bien.nombre).where(Bien.id == cls.bien_id).scalar_subquery()

    @property
    def descripcion(self) -> str | None:
        return self.bien.descripcion

    @property
    def caracteristicas(self) -> dict[str, Any]:
        return self.bien.caracteristicas

    @property
    def categoria_id(self) -> int:
        return self.bien.categoria_id

    @property
    def tipo_bien_id(self) -> int:
        return self.bien.categoria.tipo_bien_id


class UnidadFisica(Base):
    __tablename__ = "unidad_fisica"
    id: Mapped[int] = mapped_column("id_unidad_fisica", IDENTIFICADOR, Identity(), primary_key=True)
    ficha_id: Mapped[int] = mapped_column(
        "id_ficha", ForeignKey("ficha_de_bien.id_ficha"), unique=True
    )
    codigo_inventario: Mapped[str] = mapped_column("codigo_inventario", String(50), unique=True)
    numero_serie: Mapped[str] = mapped_column("numero_serie", String(100))
    ubicacion: Mapped[str] = mapped_column("ubicacion_actual", String(100))
    custodia: Mapped[str] = mapped_column("responsable_custodia", String(150))
    condicion: Mapped[str] = mapped_column("condicion", String(100))
    accesorios: Mapped[list[str]] = mapped_column("accesorios", JSON, default=list)
    fecha_adquisicion: Mapped[date | None] = mapped_column("fecha_adquisicion", Date)
    estado: Mapped[EstadoUnidad] = mapped_column(
        "estado", tipo_enumerado(EstadoUnidad, "estado_unidad"), default=EstadoUnidad.DISPONIBLE
    )
    fecha_registro: Mapped[datetime] = mapped_column(
        "fecha_registro", FechaHoraUTC(), server_default=func.now()
    )
    ficha: Mapped[FichaBien] = relationship(back_populates="unidades")

    @property
    def nombre_bien(self) -> str:
        return self.ficha.bien.nombre

    @property
    def categoria_id(self) -> int:
        return self.ficha.categoria_id

    @property
    def tipo_bien_id(self) -> int:
        return self.ficha.bien.categoria.tipo_bien_id


# La serie identifica un ejemplar aunque se escriba con otra capitalización.
CLAVE_NUMERO_SERIE = func.lower(func.trim(UnidadFisica.numero_serie))
INDICE_SERIE_UNICA = Index("uq_unidad_numero_serie", CLAVE_NUMERO_SERIE, unique=True)
