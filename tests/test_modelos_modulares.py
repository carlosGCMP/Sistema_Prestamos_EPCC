"""La fachada conserva los modelos públicos y registra todos los dominios sin conectar."""

import subprocess
import sys
from importlib import import_module
from pathlib import Path

import pytest

from app.infrastructure import models


@pytest.mark.parametrize(
    ("modulo", "nombres"),
    [
        (
            "modelos_tipos",
            (
                "IDENTIFICADOR",
                "Role",
                "PersonState",
                "UnitState",
                "ReservationState",
                "LoanState",
                "UseMode",
                "TimeUnit",
                "enum_type",
                "UTCDateTime",
            ),
        ),
        (
            "modelos_personas",
            (
                "Person",
                "Account",
                "Solicitante",
                "Administrador",
                "StudentProfile",
                "TeacherProfile",
                "AcademicRecord",
            ),
        ),
        ("modelos_inventario", ("ItemType", "Category", "Bien", "ItemCard", "PhysicalUnit")),
        ("modelos_politicas", ("LoanPolicy",)),
        ("modelos_reservas", ("Reservation",)),
        ("modelos_prestamos", ("Loan", "Renewal")),
        ("modelos_auditoria", ("AuditEvent",)),
    ],
)
def test_fachada_reexporta_los_mismos_modelos(modulo: str, nombres: tuple[str, ...]) -> None:
    dominio = import_module(f"app.infrastructure.{modulo}")
    for nombre in nombres:
        assert nombre in models.__all__
        assert getattr(models, nombre) is getattr(dominio, nombre)


def test_importar_fachada_registra_modelos_sin_conectar() -> None:
    codigo = """
import sys
import psycopg

def conexion_prohibida(*args, **kwargs):
    raise AssertionError("Importar los modelos no debe abrir conexiones")

psycopg.connect = conexion_prohibida

from sqlalchemy import inspect
from sqlalchemy.orm import configure_mappers
from app.infrastructure import models
from app.infrastructure.database import Base

configure_mappers()
assert len(Base.metadata.sorted_tables) == 45
for tabla in Base.metadata.tables.values():
    for clave in tabla.foreign_keys:
        assert clave.column.table.metadata is Base.metadata

relaciones = inspect(models.Reservation).relationships
assert relaciones["applicant"].mapper.class_ is models.Solicitante
assert relaciones["unit"].mapper.class_ is models.PhysicalUnit
assert "app.conexion_python_base_datos" not in sys.modules
"""
    resultado = subprocess.run(
        [sys.executable, "-c", codigo],
        cwd=Path(__file__).resolve().parents[1],
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert resultado.returncode == 0, resultado.stderr
    assert resultado.stdout == ""
