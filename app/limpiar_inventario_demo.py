"""Revisa el catálogo de prueba; solo escribe al indicar --apply y --database."""

from argparse import ArgumentParser
from datetime import UTC, datetime
from json import loads

from sqlalchemy import Select, delete, select, text
from sqlalchemy.orm import Session

from app.application.comun import registrar_auditoria
from app.core.configuracion import obtener_configuracion
from app.core.reglas import DIAS_POR_ROL, MAXIMO_BIENES
from app.infrastructure.base_datos import obtener_motor
from app.infrastructure.modelos import Bien, Categoria, PoliticaPrestamo, TipoBien, UnidadTiempo
from app.infrastructure.modelos_sql import (
    CaracteristicaDelBien,
    ReglasDelPrestamo,
    VersionDeLaPolitica,
)
from app.infrastructure.semillas_politicas import resumen_politica

TIPOS_CONFIRMADOS = {
    "DEMO - Laptops": ("Laptops de demostración", "Uso"),
    "DEMO - Proyectores": ("Proyectores de demostración", "Uso"),
    "hola": ("holaq", "hola"),
}


def _es_politica_inicial(politica: PoliticaPrestamo, versiones: list[VersionDeLaPolitica]) -> bool:
    rol = politica.rol.value if politica.rol else ""
    if (
        rol not in DIAS_POR_ROL
        or politica.nombre != f"Política inicial: {rol.lower()}"
        or politica.version != 1
        or politica.vigente_desde != datetime(1970, 1, 1, tzinfo=UTC)
        or politica.vigente_hasta is not None
        or not politica.activo
        or politica.maximo_unidades != MAXIMO_BIENES
        or politica.duracion_maxima != DIAS_POR_ROL[rol]
        or politica.unidad_duracion != UnidadTiempo.DIAS
        or politica.modalidades_permitidas != ["RETIRO", "EN_SITIO"]
        or politica.requiere_vigencia_academica
        or politica.requiere_garantia
        or politica.permite_prorroga
        or any(
            (
                politica.prorroga_maxima,
                politica.maximo_prorrogas,
                politica.tolerancia_minutos,
                politica.multa_diaria,
            )
        )
        or len(versiones) > 1
    ):
        return False
    try:
        return not versiones or loads(versiones[0].contenido) == resumen_politica(politica, True)
    except ValueError:
        return False


def limpiar(sesion: Session, *, aplicar: bool = False) -> list[str]:
    def leer[T](consulta: Select[T]) -> list[T]:
        return list(sesion.scalars(consulta.with_for_update() if aplicar else consulta))

    tipos = leer(
        select(TipoBien).where(TipoBien.nombre.in_(TIPOS_CONFIRMADOS)).order_by(TipoBien.id)
    )
    resultados = []
    for tipo in tipos:
        categoria_esperada, caracteristica_esperada = TIPOS_CONFIRMADOS[tipo.nombre]
        categorias = leer(select(Categoria).where(Categoria.tipo_bien_id == tipo.id))
        if any(categoria.nombre != categoria_esperada for categoria in categorias):
            resultados.append(f"{tipo.nombre}: pendiente de revisión (categorías inesperadas)")
            continue

        ids_categoria = [categoria.id for categoria in categorias]
        tiene_bienes = (
            sesion.scalar(select(Bien.id).where(Bien.categoria_id.in_(ids_categoria)).limit(1))
            is not None
        )
        caracteristicas = leer(
            select(CaracteristicaDelBien).where(
                CaracteristicaDelBien.id_categoria.in_(ids_categoria)
            )
        )
        politicas = leer(select(PoliticaPrestamo).where(PoliticaPrestamo.tipo_bien_id == tipo.id))
        ids_politica = [politica.id for politica in politicas]
        versiones = leer(
            select(VersionDeLaPolitica).where(VersionDeLaPolitica.id_politica.in_(ids_politica))
        )
        reglas = leer(select(ReglasDelPrestamo).where(ReglasDelPrestamo.id_tipo_bien == tipo.id))
        conservar = (
            tiene_bienes
            or any(c.nombre_caracteristica != caracteristica_esperada for c in caracteristicas)
            or any(
                not _es_politica_inicial(p, [v for v in versiones if v.id_politica == p.id])
                for p in politicas
            )
            or any(
                r.tipo_solicitante not in DIAS_POR_ROL
                or not r.permitido
                or r.cantidad_maxima_bienes != MAXIMO_BIENES
                or r.cantidad_maxima_prestamos != MAXIMO_BIENES
                for r in reglas
            )
        )
        if conservar:
            if tipo.activo:
                resultados.append(f"{tipo.nombre}: retirar del catálogo (tiene dependencias)")
                if aplicar:
                    tipo.activo = False
                    registrar_auditoria(
                        sesion,
                        None,
                        "TIPO_DE_PRUEBA_RETIRADO",
                        "TipoDeBien",
                        tipo.id,
                        {"nombre": tipo.nombre},
                    )
            continue

        resultados.append(
            f"{tipo.nombre}: eliminar tipo, {len(categorias)} categoría(s), "
            f"{len(caracteristicas)} característica(s) y {len(politicas)} políticas iniciales "
            f"({len(versiones)} versiones, {len(reglas)} reglas)"
        )
        if aplicar:
            sesion.execute(
                delete(VersionDeLaPolitica).where(VersionDeLaPolitica.id_politica.in_(ids_politica))
            )
            sesion.execute(delete(PoliticaPrestamo).where(PoliticaPrestamo.id.in_(ids_politica)))
            sesion.execute(
                delete(ReglasDelPrestamo).where(ReglasDelPrestamo.id_tipo_bien == tipo.id)
            )
            sesion.execute(
                delete(CaracteristicaDelBien).where(
                    CaracteristicaDelBien.id_categoria.in_(ids_categoria)
                )
            )
            sesion.execute(delete(Categoria).where(Categoria.id.in_(ids_categoria)))
            sesion.execute(delete(TipoBien).where(TipoBien.id == tipo.id))
            registrar_auditoria(
                sesion,
                None,
                "TIPO_DE_PRUEBA_ELIMINADO",
                "TipoDeBien",
                tipo.id,
                {"nombre": tipo.nombre, "categorias": [c.nombre for c in categorias]},
            )
    return resultados


def main() -> None:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="Ejecuta y confirma la limpieza")
    parser.add_argument("--database", help="Confirma el nombre exacto de la base de destino")
    opciones = parser.parse_args()
    motor = obtener_motor()
    if opciones.apply and (
        obtener_configuracion().app_env != "development"
        or not opciones.database
        or opciones.database != motor.url.database
    ):
        parser.error("--apply requiere APP_ENV=development y --database con el destino exacto")
    with Session(motor) as sesion, sesion.begin():
        if motor.dialect.name == "postgresql" and not opciones.apply:
            sesion.execute(text("SET TRANSACTION READ ONLY"))
        resultados = limpiar(sesion, aplicar=opciones.apply)
    print(
        f"Base: {motor.url.database} · {'Limpieza aplicada' if opciones.apply else 'Vista previa'}"
    )
    for resultado in resultados:
        print(resultado)
    if not resultados:
        print("No hay cambios pendientes para los tipos de prueba confirmados.")


if __name__ == "__main__":
    main()
