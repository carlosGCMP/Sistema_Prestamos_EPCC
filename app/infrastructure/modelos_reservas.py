from __future__ import annotations

from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, Identity, Index, String, Text, case, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql.elements import ColumnElement

from app.core.reglas import ahora, clasificar_reserva
from app.infrastructure.base_datos import Base
from app.infrastructure.modelos_inventario import UnidadFisica
from app.infrastructure.modelos_personas import Solicitante
from app.infrastructure.modelos_tipos import (
    IDENTIFICADOR,
    EstadoReserva,
    FechaHoraUTC,
    tipo_enumerado,
)


class Reserva(Base):
    __tablename__ = "solicitud_de_reserva"
    __table_args__ = (
        CheckConstraint("fecha_reserva < fecha_expiracion", name="ck_intervalo_solicitud"),
        Index("ix_intervalo_reserva", "id_unidad_fisica", "fecha_reserva", "fecha_expiracion"),
    )
    id: Mapped[int] = mapped_column("id_solicitud", IDENTIFICADOR, Identity(), primary_key=True)
    solicitante_id: Mapped[int] = mapped_column(
        "id_solicitante", ForeignKey("solicitante.id_solicitante")
    )
    unidad_id: Mapped[int] = mapped_column(
        "id_unidad_fisica", ForeignKey("unidad_fisica.id_unidad_fisica")
    )
    inicio: Mapped[datetime] = mapped_column("fecha_reserva", FechaHoraUTC())
    fin: Mapped[datetime] = mapped_column("fecha_expiracion", FechaHoraUTC())
    uso_previsto: Mapped[str] = mapped_column("uso_previsto", String(300))
    estado: Mapped[EstadoReserva] = mapped_column(
        "estado",
        tipo_enumerado(EstadoReserva, "estado_solicitud"),
        ForeignKey("estado_de_la_reserva.nombre_estado"),
        default=EstadoReserva.PENDIENTE,
    )
    motivo_decision: Mapped[str | None] = mapped_column("motivo_decision", Text)
    fecha_registro: Mapped[datetime] = mapped_column(
        "fecha_solicitud", FechaHoraUTC(), server_default=func.now()
    )
    solicitante: Mapped[Solicitante] = relationship()
    unidad: Mapped[UnidadFisica] = relationship()

    @property
    def nombre_solicitante(self) -> str:
        """Nombre de presentación; los vínculos siguen utilizando sus identificadores."""
        return self.solicitante.persona.nombre_completo

    @property
    def codigo_unidad(self) -> str:
        return self.unidad.codigo_inventario

    @property
    def nombre_unidad(self) -> str:
        return self.unidad.nombre_bien

    @property
    def fase_operativa(self) -> str:
        return self.fase_en(ahora())

    def fase_en(self, instante: datetime) -> str:
        return clasificar_reserva(self.estado, self.inicio, self.fin, instante)

    @classmethod
    def expresion_fase_en(cls, instante: datetime) -> ColumnElement[str]:
        return case(
            (
                (cls.estado == EstadoReserva.PENDIENTE) & (cls.inicio <= instante),
                "SIN_REVISION",
            ),
            (
                cls.estado == EstadoReserva.CONFIRMADA,
                case(
                    (cls.fin <= instante, "SIN_ENTREGA"),
                    (cls.inicio <= instante, "EN_CURSO"),
                    else_="POR_INICIAR",
                ),
            ),
            else_=cls.estado,
        )
