"""Respuestas HTTP para errores de validación, reglas e integridad."""

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError
from starlette.requests import Request

from app.application.comun import UseCaseError


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(
        _request: Request, error: RequestValidationError
    ) -> JSONResponse:
        # No devolver el cuerpo recibido: puede contener la contraseña temporal.
        detalles = [
            {"loc": list(detalle["loc"]), "msg": detalle["msg"], "type": detalle["type"]}
            for detalle in error.errors()
        ]
        return JSONResponse(status_code=422, content={"detail": detalles})

    @app.exception_handler(UseCaseError)
    async def use_case_error_handler(_request: Request, error: UseCaseError) -> JSONResponse:
        return JSONResponse(status_code=error.status_code, content={"detail": error.detail})

    @app.exception_handler(IntegrityError)
    async def integrity_error_handler(_request: Request, _error: IntegrityError) -> JSONResponse:
        return JSONResponse(
            status_code=409,
            content={"detail": "La operación viola una regla de unicidad o integridad"},
        )
