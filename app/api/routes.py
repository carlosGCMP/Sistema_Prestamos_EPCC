"""Compone las rutas HTTP de los ocho módulos."""

from fastapi import APIRouter

from app.api import catalogo, modulos, reportes, reservas, sanciones, usuarios
from app.api.errores import install_error_handlers as install_error_handlers

router = APIRouter()
router.include_router(usuarios.router)
router.include_router(catalogo.router)
router.include_router(reservas.router)
router.include_router(modulos.router)
router.include_router(reportes.router)
router.include_router(sanciones.router)
