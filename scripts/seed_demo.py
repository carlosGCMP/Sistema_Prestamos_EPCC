"""Prepara una base PostgreSQL aislada de evaluación con un padrón de prueba."""

import argparse
import csv
import hashlib
import json
import os
import re
from pathlib import Path

from pydantic import ValidationError
from sqlalchemy import Engine, make_url, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.application.comun import ZONA_LIMA, ErrorCasoUso, ahora
from app.application.datos_demo import crear_datos
from app.application.esquemas import AltaPersona
from app.application.usuarios import crear_persona
from app.core.configuracion import obtener_configuracion
from app.infrastructure.base_datos import Base, obtener_motor
from app.infrastructure.catalogos import cargar_catalogos
from app.infrastructure.esquema import validar_esquema
from app.infrastructure.modelos import Rol
from app.infrastructure.seguridad_demo import (
    CargaDemoRechazada,
    comprobar_destino,
    registrar_carga,
)

COLUMNAS = {"codigo_estudiante", "nombres", "apellidos", "semestre"}


def leer_padron(archivo: Path, clave: str) -> tuple[str, list[AltaPersona]]:
    with archivo.open(encoding="utf-8-sig", newline="") as entrada:
        lector = csv.DictReader(entrada)
        if (
            len(lector.fieldnames or []) != len(COLUMNAS)
            or set(lector.fieldnames or []) != COLUMNAS
        ):
            raise ValueError("El CSV debe tener codigo_estudiante,nombres,apellidos,semestre.")
        fila_por_codigo: dict[str, dict[str, str]] = {}
        for numero, fila in enumerate(lector, start=2):
            if set(fila) != COLUMNAS or any(valor is None for valor in fila.values()):
                raise ValueError(f"Revisa la cantidad de columnas en la fila {numero}.")
            datos = {columna: valor.strip() for columna, valor in fila.items()}
            codigo = datos["codigo_estudiante"]
            if not re.fullmatch(r"[A-Za-z0-9_-]{1,20}", codigo):
                raise ValueError(f"El código de la fila {numero} no es válido.")
            clave_codigo = codigo.casefold()
            if clave_codigo in fila_por_codigo:
                raise ValueError(f"El código de la fila {numero} está repetido.")
            if not datos["nombres"] or not datos["apellidos"]:
                raise ValueError(f"Completa los nombres y apellidos de la fila {numero}.")
            fila_por_codigo[clave_codigo] = datos

    if not fila_por_codigo:
        raise ValueError("El CSV no contiene estudiantes.")
    huella = hashlib.sha256(json.dumps(fila_por_codigo, sort_keys=True).encode()).hexdigest()[:16]
    fecha = ahora().astimezone(ZONA_LIMA).date()
    estudiantes = []
    for codigo, fila in sorted(fila_por_codigo.items()):
        token = hashlib.sha256(codigo.encode()).hexdigest()[:12]
        estudiantes.append(
            AltaPersona(
                tipo_documento="DEMO",
                numero_documento=f"EVAL-{token}",
                nombres=fila["nombres"],
                apellidos=fila["apellidos"],
                cui=f"EVAL-{token}",
                correo_institucional=f"clase_{token}@example.test",
                rol=Rol.ESTUDIANTE,
                afiliacion="EPCC",
                fecha_inicio=fecha,
                usuario=f"clase_{token}",
                contrasena=clave,
                codigo_estudiante=fila["codigo_estudiante"],
                programa="Ciencia de la Computación",
                semestre=int(fila["semestre"]),
            )
        )
    return "eval-curso-v1-" + huella, estudiantes


def cargar(motor: Engine, version: str, estudiantes: list[AltaPersona]) -> bool:
    with motor.begin() as conexion:
        conexion.execute(text("SELECT pg_advisory_xact_lock(73421001)"))
        conexion.execute(text("SELECT pg_advisory_xact_lock(73421002)"))
        if not comprobar_destino(conexion, version):
            return False
        validar_esquema(conexion, Base.metadata)
        Base.metadata.create_all(bind=conexion)
        cargar_catalogos(conexion)
        with Session(bind=conexion, autoflush=False, expire_on_commit=False) as sesion:
            crear_datos(sesion, evaluacion=True)
            for estudiante in estudiantes:
                crear_persona(sesion, estudiante, None)
            registrar_carga(sesion, version)
    return True


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", type=Path, default=Path("data/alumnos.csv"))
    args = parser.parse_args()
    motor = None
    try:
        clave = os.getenv("EPCC_DEMO_PASSWORD", "")
        if not 12 <= len(clave) <= 128:
            raise ValueError("Define EPCC_DEMO_PASSWORD con una longitud de 12 a 128 caracteres.")
        destino = os.getenv("DATABASE_URL")
        if not destino:
            raise ValueError("Define DATABASE_URL explícitamente para la base de evaluación.")
        url = make_url(destino)
        if (
            obtener_configuracion().app_env != "development"
            or url.drivername != "postgresql+psycopg"
            or url.host not in {"localhost", "127.0.0.1", "::1"}
            or not (url.database or "").startswith("epcc_eval_")
        ):
            raise ValueError("Usa una base PostgreSQL local epcc_eval_* en development.")
        version, estudiantes = leer_padron(args.csv, clave)
        motor = obtener_motor()
        creada = cargar(motor, version, estudiantes)
    except FileNotFoundError:
        raise SystemExit("Falta el padrón. Colócalo en data/alumnos.csv o indica --csv.") from None
    except ValidationError:
        raise SystemExit(
            "Hay datos del padrón o de la configuración fuera del formato esperado."
        ) from None
    except (SQLAlchemyError, ErrorCasoUso, RuntimeError):
        raise SystemExit(
            "La carga falló y se revirtió. Revisa la base y los datos de prueba."
        ) from None
    except (ValueError, CargaDemoRechazada) as error:
        raise SystemExit(str(error)) from None
    finally:
        if motor is not None:
            motor.dispose()
    if creada:
        print(f"Evaluación cargada. Estudiantes del CSV: {len(estudiantes)}.")
    else:
        print(f"El mismo padrón de {len(estudiantes)} estudiantes ya está cargado.")


if __name__ == "__main__":
    main()
