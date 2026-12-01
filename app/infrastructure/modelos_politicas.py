from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    ForeignKey,
    Identity,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.infrastructure.base_datos import Base
from app.infrastructure.modelos_tipos import (
    IDENTIFICADOR,
    FechaHoraUTC,
    Rol,
    UnidadTiempo,
    tipo_enumerado,
)


class PoliticaPrestamo(Base):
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
    nombre: Mapped[str] = mapped_column("nombre_politica", String(120))
    rol: Mapped[Rol | None] = mapped_column("tipo_solicitante", tipo_enumerado(Rol, "rol_politica"))
    tipo_bien_id: Mapped[int | None] = mapped_column(
        "id_tipo_bien", ForeignKey("tipo_de_bien.id_tipo_bien")
    )
    version: Mapped[int] = mapped_column("numero_version", Integer, default=1)
    maximo_unidades: Mapped[int] = mapped_column("cantidad_maxima_bienes", Integer)
    duracion_maxima: Mapped[int] = mapped_column("tiempo_maximo_prestamo", Integer)
    prorroga_maxima: Mapped[int] = mapped_column("tiempo_maximo_prorroga", Integer, default=0)
    unidad_duracion: Mapped[UnidadTiempo] = mapped_column(
        "unidad_tiempo", tipo_enumerado(UnidadTiempo, "unidad_tiempo")
    )
    modalidades_permitidas: Mapped[list[str]] = mapped_column(
        "modalidades_permitidas", JSON, default=list
    )
    requiere_vigencia_academica: Mapped[bool] = mapped_column(
        "requiere_vigencia_academica", Boolean, default=False
    )
    requiere_garantia: Mapped[bool] = mapped_column("requiere_garantia", Boolean, default=False)
    permite_prorroga: Mapped[bool] = mapped_column("permite_prorroga", Boolean, default=False)
    maximo_prorrogas: Mapped[int] = mapped_column("cantidad_maxima_prorrogas", Integer, default=0)
    tolerancia_minutos: Mapped[int] = mapped_column("tolerancia_minutos", Integer, default=0)
    multa_diaria: Mapped[Decimal] = mapped_column("multa_diaria", Numeric(10, 2), default=0)
    vigente_desde: Mapped[datetime] = mapped_column("vigencia_inicio", FechaHoraUTC())
    vigente_hasta: Mapped[datetime | None] = mapped_column("vigencia_fin", FechaHoraUTC())
    activo: Mapped[bool] = mapped_column("activo", Boolean, default=True)
