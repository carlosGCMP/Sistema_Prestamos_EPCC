from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    CheckConstraint,
    Enum,
    ForeignKey,
    Identity,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    case,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql.elements import ColumnElement

from app.infrastructure.base_datos import Base
from app.infrastructure.modelos_tipos import (
    IDENTIFICADOR,
    EstadoPrestamo,
    EstadoUnidad,
    FechaHoraUTC,
    ModalidadUso,
)

ESTADOS_PRESTAMO_ABIERTO = (EstadoPrestamo.ACTIVO, EstadoPrestamo.VENCIDO)


class Prestamo(Base):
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
    solicitante_id: Mapped[int] = mapped_column(
        "id_solicitante", ForeignKey("solicitante.id_solicitante", name="fk_prestamo_solicitante")
    )
    administrador_id: Mapped[int] = mapped_column(
        "id_administrador",
        ForeignKey("administrador.id_administrador", name="fk_prestamo_administrador"),
    )
    unidad_id: Mapped[int] = mapped_column(
        "id_unidad_fisica",
        ForeignKey("unidad_fisica.id_unidad_fisica", name="fk_prestamo_unidad_fisica"),
    )
    reserva_origen_id: Mapped[int | None] = mapped_column(
        "id_solicitud_origen",
        ForeignKey("solicitud_de_reserva.id_solicitud", name="fk_prestamo_solicitud_origen"),
        unique=True,
    )
    aprobacion_id: Mapped[int | None] = mapped_column(
        "id_prestamo_aprobado",
        ForeignKey(
            "prestamo_aprobado_de_reserva.id_prestamo_aprobado", name="fk_prestamo_aprobacion"
        ),
        unique=True,
    )
    inicio: Mapped[datetime] = mapped_column("fecha_inicio", FechaHoraUTC())
    vencimiento: Mapped[datetime] = mapped_column("fecha_vencimiento", FechaHoraUTC())
    modalidad: Mapped[ModalidadUso] = mapped_column(
        "modalidad_uso",
        Enum(
            ModalidadUso,
            name="modalidad_uso",
            native_enum=False,
            create_constraint=False,
            values_callable=lambda items: [item.value for item in items],
        ),
    )
    condicion_entrega: Mapped[str] = mapped_column("condicion_entrega", String(200))
    accesorios_entregados: Mapped[list[str]] = mapped_column(
        "accesorios_entregados", JSON, default=list
    )
    politica_aplicada: Mapped[dict[str, Any]] = mapped_column("politica_aplicada", JSON)
    estado: Mapped[EstadoPrestamo] = mapped_column(
        "estado",
        Enum(
            EstadoPrestamo,
            name="estado_prestamo",
            native_enum=False,
            create_constraint=False,
            values_callable=lambda items: [item.value for item in items],
        ),
        ForeignKey("estado_del_prestamo.nombre_estado", name="fk_prestamo_estado"),
        default=EstadoPrestamo.ACTIVO,
    )
    fecha_devolucion: Mapped[datetime | None] = mapped_column("fecha_devolucion", FechaHoraUTC())
    condicion_devolucion: Mapped[str | None] = mapped_column("condicion_devolucion", String(200))
    accesorios_recibidos: Mapped[list[str] | None] = mapped_column("accesorios_recibidos", JSON)
    destino_unidad: Mapped[EstadoUnidad | None] = mapped_column(
        "destino_unidad",
        Enum(
            EstadoUnidad,
            name="destino_unidad",
            native_enum=False,
            create_constraint=False,
            values_callable=lambda items: [item.value for item in items],
        ),
    )
    fecha_cierre: Mapped[datetime | None] = mapped_column("fecha_cierre", FechaHoraUTC())
    motivo_cierre: Mapped[str | None] = mapped_column("motivo_cierre", Text)
    fecha_registro: Mapped[datetime] = mapped_column(
        "fecha_registro", FechaHoraUTC(), server_default=func.now()
    )
    ampliaciones: Mapped[list[AmpliacionPrestamo]] = relationship(
        back_populates="prestamo", order_by="AmpliacionPrestamo.numero"
    )

    def estado_en(self, instante: datetime) -> EstadoPrestamo:
        """Los préstamos abiertos se clasifican por su vencimiento efectivo."""
        if self.estado in ESTADOS_PRESTAMO_ABIERTO:
            return EstadoPrestamo.VENCIDO if self.vencimiento < instante else EstadoPrestamo.ACTIVO
        return self.estado

    @classmethod
    def expresion_estado_en(cls, instante: datetime) -> ColumnElement[str]:
        return case(
            (
                cls.estado.in_(ESTADOS_PRESTAMO_ABIERTO),
                case(
                    (cls.vencimiento < instante, EstadoPrestamo.VENCIDO),
                    else_=EstadoPrestamo.ACTIVO,
                ),
            ),
            else_=cls.estado,
        )


class AmpliacionPrestamo(Base):
    __tablename__ = "ampliacion_devolucion_prestamo"
    __table_args__ = (
        UniqueConstraint("id_prestamo", "numero_ampliacion", name="uq_numero_ampliacion"),
        CheckConstraint(
            "nueva_fecha_devolucion > fecha_devolucion_anterior", name="ck_fechas_ampliacion"
        ),
    )
    id: Mapped[int] = mapped_column("id_ampliacion", IDENTIFICADOR, Identity(), primary_key=True)
    prestamo_id: Mapped[int] = mapped_column("id_prestamo", ForeignKey("prestamo.id_prestamo"))
    numero: Mapped[int] = mapped_column("numero_ampliacion", Integer)
    vencimiento_anterior: Mapped[datetime] = mapped_column(
        "fecha_devolucion_anterior", FechaHoraUTC()
    )
    nuevo_vencimiento: Mapped[datetime] = mapped_column("nueva_fecha_devolucion", FechaHoraUTC())
    administrador_id: Mapped[int] = mapped_column(
        "id_administrador", ForeignKey("administrador.id_administrador")
    )
    fecha_autorizacion: Mapped[datetime] = mapped_column(
        "fecha_ampliacion", FechaHoraUTC(), server_default=func.now()
    )
    observaciones: Mapped[str | None] = mapped_column("observaciones", Text)
    prestamo: Mapped[Prestamo] = relationship(back_populates="ampliaciones")
