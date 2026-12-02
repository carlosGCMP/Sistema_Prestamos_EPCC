"""Compone las rutas HTTP de la aplicación."""

from fastapi import APIRouter

from app.api import (
    catalogo,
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
router.include_router(prestamos.router)
router.include_router(reportes.router)
router.include_router(sanciones.router)
