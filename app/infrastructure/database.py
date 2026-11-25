
"""
Configuración de la base de datos.

Responsabilidades:
- Esperar a que PostgreSQL esté disponible.
- Obtener el motor de conexión.
- Validar que las tablas creadas mediante los scripts SQL
  tengan la estructura esperada por los modelos ORM.
- Cargar catálogos y políticas iniciales.
- Administrar las sesiones de SQLAlchemy.

La creación de tablas corresponde exclusivamente a los scripts SQL.
"""

import time

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session

from fastapi import Depends

from app.infrastructure.schema import validar_esquema


class Base(DeclarativeBase):
    """Base declarativa común para los modelos ORM."""
    pass


def esperar_base_datos(
    intentos: int = 10,
    espera: int = 2
) -> None:
    """
    Espera hasta que PostgreSQL esté disponible.
    """
    from app.conexion_python_base_datos import DATABASE_URL

    if not DATABASE_URL:
        raise RuntimeError(
            "No se ha configurado DATABASE_URL."
        )

    from sqlalchemy import create_engine

    motor_temporal = create_engine(DATABASE_URL)

    for intento in range(intentos):
        try:
            with motor_temporal.connect():
                print("Conexión con PostgreSQL establecida.")
                motor_temporal.dispose()
                return

        except Exception:
            if intento == intentos - 1:
                motor_temporal.dispose()
                raise RuntimeError(
                    "No se pudo conectar con PostgreSQL."
                )

            print(
                f"Esperando base de datos... "
                f"({intento + 1}/{intentos})"
            )
            time.sleep(espera)


def obtener_motor():
    """
    Obtiene el motor de conexión configurado para la aplicación.
    """
    esperar_base_datos()

    from app.conexion_python_base_datos import motor_base_datos

    return motor_base_datos


def inicializar_base_datos() -> None:
    """
    Valida el esquema existente y carga los datos iniciales.

    Las tablas deben existir previamente porque son creadas
    mediante los scripts SQL del proyecto.
    """

    # Importar los modelos para registrar todas las tablas
    # en Base.metadata.
    import app.infrastructure.models

    from app.application.catalogos import cargar_catalogos
    from app.application.politicas import cargar_politicas_iniciales

    motor = obtener_motor()

    with motor.connect() as conexion:

        # Comprobar que la estructura SQL coincida con los modelos.
        validar_esquema(conexion, Base.metadata)

    # Cargar datos iniciales.
    cargar_catalogos()
    cargar_politicas_iniciales()


def crear_sesion() -> Session:
    """
    Crea una sesión de SQLAlchemy.
    """
    from app.conexion_python_base_datos import SessionBaseDatos

    return SessionBaseDatos()


def abrir_sesion():
    """
    Abre una sesión y administra su ciclo de vida.
    """
    sesion = crear_sesion()

    try:
        yield sesion
        sesion.commit()

    except Exception:
        sesion.rollback()
        raise

    finally:
        sesion.close()


def obtener_sesion(
    sesion: Session = Depends(abrir_sesion)
):
    """
    Dependencia de FastAPI para obtener una sesión.
    """
    return sesion


# Alias para mantener compatibilidad con imports anteriores.
get_session = obtener_sesion
