"""La fachada conserva los modelos públicos y registra todos los dominios sin conectar."""

import subprocess
import sys
from importlib import import_module
from pathlib import Path

import pytest

from app.infrastructure import modelos


@pytest.mark.parametrize(
    ("modulo", "nombres"),
    [
        (
            "modelos_tipos",
            (
                "IDENTIFICADOR",
                "Rol",
                "EstadoPersona",
                "EstadoUnidad",
                "EstadoReserva",
                "EstadoPrestamo",
                "ModalidadUso",
                "UnidadTiempo",
                "tipo_enumerado",
                "FechaHoraUTC",
            ),
        ),
        (
            "modelos_personas",
            (
                "Persona",
                "Cuenta",
                "Solicitante",
                "Administrador",
                "PerfilEstudiante",
                "PerfilDocente",
                "InformacionAcademica",
            ),
        ),
        ("modelos_inventario", ("TipoBien", "Categoria", "Bien", "FichaBien", "UnidadFisica")),
        ("modelos_politicas", ("PoliticaPrestamo",)),
        ("modelos_reservas", ("Reserva",)),
        ("modelos_prestamos", ("Prestamo", "AmpliacionPrestamo")),
        ("modelos_auditoria", ("EventoAuditoria",)),
    ],
)
def test_fachada_reexporta_los_mismos_modelos(modulo: str, nombres: tuple[str, ...]) -> None:
    dominio = import_module(f"app.infrastructure.{modulo}")
    for nombre in nombres:
        assert nombre in modelos.__all__
        assert getattr(modelos, nombre) is getattr(dominio, nombre)


def test_importar_fachada_registra_modelos_sin_conectar() -> None:
    codigo = """
import sys
import psycopg

def conexion_prohibida(*args, **kwargs):
    raise AssertionError("Importar los modelos no debe abrir conexiones")

psycopg.connect = conexion_prohibida

from sqlalchemy import inspect
from sqlalchemy.orm import configure_mappers
from app.infrastructure import modelos
from app.infrastructure.base_datos import Base

configure_mappers()
assert len(Base.metadata.sorted_tables) == 45
for tabla in Base.metadata.tables.values():
    for clave in tabla.foreign_keys:
        assert clave.column.table.metadata is Base.metadata

relaciones = inspect(modelos.Reserva).relationships
assert relaciones["solicitante"].mapper.class_ is modelos.Solicitante
assert relaciones["unidad"].mapper.class_ is modelos.UnidadFisica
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
