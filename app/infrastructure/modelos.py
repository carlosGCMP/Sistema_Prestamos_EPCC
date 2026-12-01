"""Fachada pública de los modelos ORM del sistema.

Las clases están organizadas por dominio en módulos independientes.
"""

# Registrar las tablas auxiliares en el mismo metadata de SQLAlchemy.
from app.infrastructure import modelos_sql  # noqa: F401
from app.infrastructure.modelos_auditoria import EventoAuditoria
from app.infrastructure.modelos_inventario import (
    Bien,
    Categoria,
    FichaBien,
    TipoBien,
    UnidadFisica,
)
from app.infrastructure.modelos_personas import (
    Administrador,
    Cuenta,
    InformacionAcademica,
    PerfilDocente,
    PerfilEstudiante,
    Persona,
    Solicitante,
)
from app.infrastructure.modelos_politicas import PoliticaPrestamo
from app.infrastructure.modelos_prestamos import AmpliacionPrestamo, Prestamo
from app.infrastructure.modelos_reservas import Reserva
from app.infrastructure.modelos_tipos import (
    IDENTIFICADOR,
    EstadoPersona,
    EstadoPrestamo,
    EstadoReserva,
    EstadoUnidad,
    FechaHoraUTC,
    ModalidadUso,
    Rol,
    UnidadTiempo,
    tipo_enumerado,
)

__all__ = [
    "IDENTIFICADOR",
    "InformacionAcademica",
    "Cuenta",
    "Administrador",
    "EventoAuditoria",
    "Bien",
    "Categoria",
    "FichaBien",
    "TipoBien",
    "Prestamo",
    "PoliticaPrestamo",
    "EstadoPrestamo",
    "Persona",
    "EstadoPersona",
    "UnidadFisica",
    "AmpliacionPrestamo",
    "Reserva",
    "EstadoReserva",
    "Rol",
    "Solicitante",
    "PerfilEstudiante",
    "PerfilDocente",
    "UnidadTiempo",
    "EstadoUnidad",
    "ModalidadUso",
    "FechaHoraUTC",
    "tipo_enumerado",
]
