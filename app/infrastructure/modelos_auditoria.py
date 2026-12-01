from __future__ import annotations

import json
from datetime import datetime
from typing import Any

from sqlalchemy import ForeignKey, Identity, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.infrastructure.base_datos import Base
from app.infrastructure.modelos_tipos import IDENTIFICADOR, FechaHoraUTC


class EventoAuditoria(Base):
    __tablename__ = "registro_auditoria"
    id: Mapped[int] = mapped_column("id_registro", IDENTIFICADOR, Identity(), primary_key=True)
    actor_id: Mapped[int | None] = mapped_column("id_cuenta", ForeignKey("cuenta.id_cuenta"))
    tipo_evento_id: Mapped[int] = mapped_column(
        "id_tipo_evento", ForeignKey("tipo_de_evento.id_tipo_evento")
    )
    tipo_actor: Mapped[str] = mapped_column("tipo_actor", String(30))
    accion: Mapped[str] = mapped_column("accion", String(100))
    tipo_entidad: Mapped[str] = mapped_column("tipo_entidad", String(80))
    entidad_id: Mapped[str] = mapped_column("id_entidad", String(30))
    resultado: Mapped[str] = mapped_column("resultado", String(30), default="OK")
    descripcion: Mapped[str] = mapped_column("descripcion", Text, default="{}")
    fecha_evento: Mapped[datetime] = mapped_column(
        "fecha", FechaHoraUTC(), server_default=func.now()
    )

    @property
    def detalles(self) -> dict[str, Any]:
        try:
            valor = json.loads(self.descripcion)
        except ValueError:
            return {"descripcion": self.descripcion}
        return dict(valor) if isinstance(valor, dict) else {"descripcion": valor}

    @detalles.setter
    def detalles(self, valor: dict[str, Any]) -> None:
        self.descripcion = json.dumps(valor, ensure_ascii=False)
