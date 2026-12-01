"""Crea reglas iniciales solo donde nunca se publicó una política; no sobrescribe cambios."""

import json
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import Connection, select
from sqlalchemy.orm import Session

from app.core.reglas import DIAS_POR_ROL, MAXIMO_BIENES
from app.infrastructure.modelos import PoliticaPrestamo, Rol, TipoBien, UnidadTiempo
from app.infrastructure.modelos_sql import ReglasDelPrestamo, VersionDeLaPolitica


def resumen_politica(politica: PoliticaPrestamo, permitido: bool) -> dict[str, Any]:
    return {
        "policy_id": str(politica.id),
        "version": politica.version,
        "role": politica.rol.value if politica.rol else None,
        "item_type_id": str(politica.tipo_bien_id),
        "name": politica.nombre,
        "max_units": politica.maximo_unidades,
        "max_duration": politica.duracion_maxima,
        "duration_unit": politica.unidad_duracion.value,
        "permitted": permitido,
        "valid_from": politica.vigente_desde.isoformat(),
        "valid_until": politica.vigente_hasta.isoformat() if politica.vigente_hasta else None,
    }


def guardar_version(sesion: Session, politica: PoliticaPrestamo, permitido: bool) -> None:
    sesion.add(
        VersionDeLaPolitica(
            id_politica=politica.id,
            contenido=json.dumps(resumen_politica(politica, permitido), ensure_ascii=False),
        )
    )


def crear_predeterminadas(sesion: Session, tipo_id: int) -> None:
    for rol, dias in DIAS_POR_ROL.items():
        if (
            sesion.scalar(
                select(PoliticaPrestamo.id)
                .where(
                    PoliticaPrestamo.tipo_bien_id == tipo_id,
                    PoliticaPrestamo.rol == Rol(rol),
                )
                .limit(1)
            )
            is not None
        ):
            continue
        regla = sesion.scalar(
            select(ReglasDelPrestamo).where(
                ReglasDelPrestamo.id_tipo_bien == tipo_id,
                ReglasDelPrestamo.tipo_solicitante == rol,
            )
        )
        # Si ya había una regla manual, conservar también sus restricciones de cupo.
        maximo = (
            min(MAXIMO_BIENES, regla.cantidad_maxima_bienes, regla.cantidad_maxima_prestamos)
            if regla
            else MAXIMO_BIENES
        )
        permitido = regla.permitido and maximo > 0 if regla else True
        politica = PoliticaPrestamo(
            nombre=f"Política inicial: {rol.lower()}",
            rol=Rol(rol),
            tipo_bien_id=tipo_id,
            maximo_unidades=max(1, maximo),
            duracion_maxima=dias,
            unidad_duracion=UnidadTiempo.DIAS,
            modalidades_permitidas=["RETIRO", "EN_SITIO"],
            vigente_desde=datetime(1970, 1, 1, tzinfo=UTC),
        )
        sesion.add(politica)
        sesion.flush()
        if regla is None:
            sesion.add(
                ReglasDelPrestamo(
                    id_tipo_bien=tipo_id,
                    tipo_solicitante=rol,
                    cantidad_maxima_prestamos=MAXIMO_BIENES,
                    cantidad_maxima_bienes=MAXIMO_BIENES,
                    permitido=True,
                )
            )
        guardar_version(sesion, politica, permitido)
    sesion.flush()


def cargar_politicas_iniciales(conexion: Connection) -> None:
    # La conexión ya tiene una transacción de arranque. Aquí solo se hace flush.
    with Session(bind=conexion, autoflush=False) as sesion:
        for identificador in sesion.scalars(select(TipoBien.id)).all():
            crear_predeterminadas(sesion, identificador)
