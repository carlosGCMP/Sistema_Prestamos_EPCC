"""Rutas de sanciones para el titular del préstamo y administradores."""

from fastapi import APIRouter

from app.application import sanciones
from app.application.sanciones import AltaSancion, DecisionSancion, Motivo
from app.application.schemas import Id
from app.core.security import AdminActor, MemberActor, SessionDep

router = APIRouter(prefix="/sanctions", tags=["sanciones"])


@router.get("")
def listar(
    actor: MemberActor, sesion: SessionDep, loan_id: Id | None = None
) -> list[dict[str, object]]:
    return sanciones.listar(sesion, actor, loan_id)


@router.post("", status_code=201)
def registrar(datos: AltaSancion, actor: AdminActor, sesion: SessionDep) -> dict[str, str]:
    return {"id": str(sanciones.registrar(sesion, datos, actor))}


@router.post("/{identificador}/appeal", status_code=204)
def apelar(identificador: Id, datos: Motivo, actor: MemberActor, sesion: SessionDep) -> None:
    sanciones.apelar(sesion, identificador, datos, actor)


@router.post("/{identificador}/decision", status_code=204)
def resolver(
    identificador: Id, datos: DecisionSancion, actor: AdminActor, sesion: SessionDep
) -> None:
    sanciones.resolver(sesion, identificador, datos, actor)
