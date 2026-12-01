"""Compone las rutas HTTP de los ocho módulos."""

from fastapi import APIRouter

from app.api import (
    academico,
    catalogo,
    politicas,
    prestamos,
    reportes,
    reservas,
    sanciones,
    usuarios,
)

router = APIRouter()
router.include_router(usuarios.router)
router.include_router(catalogo.router)
router.include_router(reservas.router)
router.include_router(politicas.router)
router.include_router(prestamos.router)
router.include_router(academico.router)
router.include_router(reportes.router)
router.include_router(sanciones.router)
