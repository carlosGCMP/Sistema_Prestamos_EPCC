from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum

from sqlalchemy import BigInteger, DateTime, Enum, Integer, TypeDecorator

# SQLite necesita INTEGER para autoincrementar durante las pruebas; PostgreSQL usa BIGINT.
IDENTIFICADOR = BigInteger().with_variant(Integer, "sqlite")


class Rol(StrEnum):
    ESTUDIANTE = "ESTUDIANTE"
    DOCENTE = "DOCENTE"
    ADMINISTRATIVO = "PERSONAL_ADMINISTRATIVO"
    ADMIN_INVENTARIO = "ADMIN_INVENTARIO"  # Compatibilidad con procesos históricos.


class EstadoPersona(StrEnum):
    ACTIVA = "ACTIVA"
    INACTIVA = "INACTIVA"


class EstadoUnidad(StrEnum):
    DISPONIBLE = "DISPONIBLE"
    PRESTADA = "PRESTADA"
    MANTENIMIENTO = "MANTENIMIENTO"
    BAJA = "BAJA"


class EstadoReserva(StrEnum):
    PENDIENTE = "PENDIENTE"
    CONFIRMADA = "CONFIRMADA"
    RECHAZADA = "RECHAZADA"
    CANCELADA = "CANCELADA"
    ATENDIDA = "ATENDIDA"
    VENCIDA = "VENCIDA"


class EstadoPrestamo(StrEnum):
    ACTIVO = "ACTIVO"
    VENCIDO = "VENCIDO"
    DEVUELTO = "DEVUELTO"
    CERRADO_POR_PERDIDA = "CERRADO_POR_PERDIDA"


class ModalidadUso(StrEnum):
    EN_SITIO = "EN_SITIO"
    RETIRO = "RETIRO"


class UnidadTiempo(StrEnum):
    HORAS = "HORAS"
    DIAS = "DIAS"


def tipo_enumerado(enumeracion: type[StrEnum], nombre: str) -> Enum:
    """Estados legibles almacenados como VARCHAR con una restricción CHECK."""
    return Enum(
        enumeracion,
        name=nombre,
        native_enum=False,
        create_constraint=True,
        values_callable=lambda miembros: [miembro.value for miembro in miembros],
    )


class FechaHoraUTC(TypeDecorator[datetime]):
    """Guarda instantes UTC y conserva la zona horaria también en las pruebas."""

    impl = DateTime
    cache_ok = True

    def load_dialect_impl(self, dialect):  # type: ignore[no-untyped-def]
        return dialect.type_descriptor(DateTime(timezone=True))

    def process_bind_param(self, valor: datetime | None, dialect):  # type: ignore[no-untyped-def]
        if valor is None:
            return None
        if valor.tzinfo is None or valor.utcoffset() is None:
            raise ValueError("Los instantes deben incluir zona horaria")
        return valor.astimezone(UTC)

    def process_result_value(self, valor: datetime | None, dialect):  # type: ignore[no-untyped-def]
        if valor is None:
            return None
        return valor.replace(tzinfo=UTC) if valor.tzinfo is None else valor.astimezone(UTC)
