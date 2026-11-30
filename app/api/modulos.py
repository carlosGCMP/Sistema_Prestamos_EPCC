"""Agrupa préstamos, políticas y vinculación académica."""

from fastapi import APIRouter

from app.api import academico, politicas, prestamos

router = APIRouter()
router.include_router(politicas.router)
router.include_router(prestamos.router)
router.include_router(academico.router)
