"""Fachada pública de los modelos ORM del sistema.

Las clases están organizadas por dominio en módulos independientes.
"""

from app.infrastructure.modelos_tipos import (
    IDENTIFICADOR,
    Role,
    PersonState,
    UnitState,
    ReservationState,
    LoanState,
    UseMode,
    TimeUnit,
    enum_type,
    UTCDateTime,
)

from app.infrastructure.modelos_personas import (
    Person,
    Account,
    Solicitante,
    Administrador,
    StudentProfile,
    TeacherProfile,
    AcademicRecord,
)

from app.infrastructure.modelos_inventario import (
    ItemType,
    Category,
    Bien,
    ItemCard,
    PhysicalUnit,
)

from app.infrastructure.modelos_politicas import (
    LoanPolicy,
)

from app.infrastructure.modelos_reservas import (
    Reservation,
)

from app.infrastructure.modelos_prestamos import (
    Loan,
    Renewal,
)

from app.infrastructure.modelos_auditoria import (
    AuditEvent,
)

# Registrar las tablas auxiliares en el mismo metadata de SQLAlchemy.
from app.infrastructure import modelos_sql  # noqa: E402, F401
