"""Rutas de sanciones para el titular del préstamo y administradores."""

from fastapi import APIRouter, Query

from app.application import sanciones
from app.application.esquemas import Identificador
from app.application.sanciones import AltaSancion, DecisionSancion, Motivo
from app.core.seguridad import ActorAdministrador, ActorAutenticado, SesionPeticion

router = APIRouter(prefix="/sanctions", tags=["sanciones"])


@router.get("")
def listar(
    actor: ActorAutenticado,
    sesion: SesionPeticion,
    loan_id: Identificador | None = None,
    person_id: Identificador | None = None,
    limit: int = Query(default=200, ge=1, le=500),
    offset: int = Query(default=0, ge=0, le=2147483647),
) -> list[dict[str, object]]:
    return sanciones.listar(
        sesion, actor, loan_id, persona_id=person_id, limite=limit, desplazamiento=offset
    )


@router.post("", status_code=201)
def registrar(
    datos: AltaSancion, actor: ActorAdministrador, sesion: SesionPeticion
) -> dict[str, str]:
    return {"id": str(sanciones.registrar(sesion, datos, actor))}


@router.post("/{identificador}/appeal", status_code=204)
def apelar(
    identificador: Identificador, datos: Motivo, actor: ActorAutenticado, sesion: SesionPeticion
) -> None:
    sanciones.apelar(sesion, identificador, datos, actor)


@router.post("/{identificador}/decision", status_code=204)
def resolver(
    identificador: Identificador,
    datos: DecisionSancion,
    actor: ActorAdministrador,
    sesion: SesionPeticion,
) -> None:
    sanciones.resolver(sesion, identificador, datos, actor)
