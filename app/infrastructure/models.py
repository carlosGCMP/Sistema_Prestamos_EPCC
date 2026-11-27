"""Fachada pública de los modelos ORM del sistema.

Las clases están organizadas por dominio en módulos independientes.
"""

# Registrar las tablas auxiliares en el mismo metadata de SQLAlchemy.
from app.infrastructure import modelos_sql  # noqa: F401
from app.infrastructure.modelos_auditoria import AuditEvent
from app.infrastructure.modelos_inventario import (
    Bien,
    Category,
    ItemCard,
    ItemType,
    PhysicalUnit,
)
from app.infrastructure.modelos_personas import (
    AcademicRecord,
    Account,
    Administrador,
    Person,
    Solicitante,
    StudentProfile,
    TeacherProfile,
)
from app.infrastructure.modelos_politicas import LoanPolicy
from app.infrastructure.modelos_prestamos import Loan, Renewal
from app.infrastructure.modelos_reservas import Reservation
from app.infrastructure.modelos_tipos import (
    IDENTIFICADOR,
    LoanState,
    PersonState,
    ReservationState,
    Role,
    TimeUnit,
    UnitState,
    UseMode,
    UTCDateTime,
    enum_type,
)

__all__ = [
    "IDENTIFICADOR",
    "AcademicRecord",
    "Account",
    "Administrador",
    "AuditEvent",
    "Bien",
    "Category",
    "ItemCard",
    "ItemType",
    "Loan",
    "LoanPolicy",
    "LoanState",
    "Person",
    "PersonState",
    "PhysicalUnit",
    "Renewal",
    "Reservation",
    "ReservationState",
    "Role",
    "Solicitante",
    "StudentProfile",
    "TeacherProfile",
    "TimeUnit",
    "UnitState",
    "UseMode",
    "UTCDateTime",
    "enum_type",
]
