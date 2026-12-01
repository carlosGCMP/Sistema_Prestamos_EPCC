"""Respuestas HTTP para errores de validación, reglas e integridad."""

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError
from starlette.requests import Request

from app.application.comun import ErrorCasoUso


def instalar_manejadores_errores(app: FastAPI) -> None:
    @app.exception_handler(RequestValidationError)
    async def manejar_error_validacion(
        _peticion: Request, error: RequestValidationError
    ) -> JSONResponse:
        # No devolver el cuerpo recibido: puede contener la contraseña temporal.
        detalles = [
            {"loc": list(detalle["loc"]), "msg": detalle["msg"], "type": detalle["type"]}
            for detalle in error.errors()
        ]
        return JSONResponse(status_code=422, content={"detail": detalles})

    @app.exception_handler(ErrorCasoUso)
    async def manejar_error_caso_uso(_peticion: Request, error: ErrorCasoUso) -> JSONResponse:
        return JSONResponse(status_code=error.status_code, content={"detail": error.detail})

    @app.exception_handler(IntegrityError)
    async def manejar_error_integridad(_peticion: Request, _error: IntegrityError) -> JSONResponse:
        return JSONResponse(
            status_code=409,
            content={"detail": "La operación viola una regla de unicidad o integridad"},
        )
