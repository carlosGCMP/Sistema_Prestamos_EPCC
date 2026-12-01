"""Casos de uso de personas y cuentas."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.application.comun import ErrorCasoUso, ahora, registrar_auditoria
from app.application.esquemas import AltaPersona, CambioRol, EdicionPersona
from app.application.reservas import cancelar_reserva
from app.core.seguridad import calcular_hash_contrasena, invalidar_sesiones
from app.infrastructure.modelos import (
    Administrador,
    Cuenta,
    EstadoPersona,
    EstadoReserva,
    PerfilDocente,
    PerfilEstudiante,
    Persona,
    Reserva,
    Rol,
    Solicitante,
)
from app.infrastructure.modelos_sql import PersonalAdministrativo


def crear_persona(sesion: Session, datos: AltaPersona, actor: Persona | None) -> Persona:
    persona = Persona(
        cui=datos.cui,
        tipo_documento=datos.tipo_documento,
        numero_documento=datos.numero_documento,
        nombres=datos.nombres or datos.nombre_completo,
        apellidos=datos.apellidos or "",
        telefono=datos.telefono,
        correo_institucional=datos.correo_institucional,
        rol=datos.rol,
        afiliacion=datos.afiliacion,
        fecha_inicio=datos.fecha_inicio,
        fecha_fin=datos.fecha_fin,
    )
    sesion.add(persona)
    sesion.flush()

    persona.cuenta = Cuenta(
        persona_id=persona.id,
        usuario=datos.usuario,
        hash_contrasena=calcular_hash_contrasena(datos.contrasena),
    )
    sesion.flush()
    persona.solicitante = Solicitante(persona_id=persona.id, cuenta_id=persona.cuenta.id)
    if datos.es_admin:
        persona.cuenta.administrador = Administrador(cuenta_id=persona.cuenta.id)
    sesion.flush()
    if datos.rol == Rol.ESTUDIANTE:
        sesion.add(
            PerfilEstudiante(
                persona_id=persona.id,
                solicitante_id=persona.solicitante.id,
                codigo_universitario=datos.codigo_estudiante or datos.cui,
                programa=datos.programa,
                semestre=datos.semestre,
            )
        )
    elif datos.rol == Rol.DOCENTE:
        sesion.add(
            PerfilDocente(
                persona_id=persona.id,
                solicitante_id=persona.solicitante.id,
                codigo_institucional=datos.codigo_docente,
                especialidad=datos.especialidad,
                departamento=datos.departamento,
                cargo=datos.cargo,
            )
        )
    else:
        sesion.add(
            PersonalAdministrativo(
                id_solicitante=persona.solicitante.id,
                id_persona=persona.id,
                codigo_personal=datos.codigo_personal or datos.numero_documento,
                departamento=datos.departamento,
                cargo=datos.cargo,
            )
        )
    registrar_auditoria(sesion, actor or persona, "PERSONA_REGISTRADA", "Persona", persona.id)
    return persona


def _persona_bloqueada(sesion: Session, persona_id: int) -> Persona:
    persona = sesion.scalar(
        select(Persona)
        .where(Persona.id == persona_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if persona is None:
        raise ErrorCasoUso(404, "Persona no encontrada")
    return persona


def desactivar_cuenta(sesion: Session, persona_id: int, actor: Persona) -> Persona:
    # Fijar el mismo orden de bloqueo evita que dos bajas simultáneas dejen cero administradores.
    administradores = list(
        sesion.scalars(
            select(Persona)
            .where(
                Persona.activo.is_(True),
                Persona.cuenta.has((Cuenta.situacion == "activa") & Cuenta.administrador.has()),
            )
            .order_by(Persona.id)
            .with_for_update()
        )
    )
    persona = _persona_bloqueada(sesion, persona_id)
    if persona.activo and persona.es_admin and persona.cuenta and persona.cuenta.activo:
        if len(administradores) <= 1:
            raise ErrorCasoUso(409, "Debe quedar al menos un administrador activo")
    if not persona.activo:
        return persona
    _cancelar_reservas_abiertas(sesion, persona, actor, "Cuenta desactivada")
    persona.estado = EstadoPersona.INACTIVA
    if persona.cuenta:
        persona.cuenta.activo = False
        invalidar_sesiones(sesion, persona.cuenta)
    registrar_auditoria(sesion, actor, "PERSONA_DESACTIVADA", "Persona", persona.id)
    return persona


def _cancelar_reservas_abiertas(
    sesion: Session, persona: Persona, actor: Persona, motivo: str
) -> None:
    if persona.solicitante is None:
        return
    ids = sesion.scalars(
        select(Reserva.id)
        .where(
            Reserva.solicitante_id == persona.solicitante.id,
            Reserva.fin > ahora(),
            Reserva.estado.in_((EstadoReserva.PENDIENTE, EstadoReserva.CONFIRMADA)),
        )
        .order_by(Reserva.id)
        .with_for_update()
    ).all()
    for ident in ids:
        cancelar_reserva(sesion, ident, actor, motivo)


def editar_persona(
    sesion: Session, persona_id: int, datos: EdicionPersona, actor: Persona
) -> Persona:
    persona = _persona_bloqueada(sesion, persona_id)
    persona.nombres = datos.nombres
    persona.apellidos = datos.apellidos
    persona.correo_institucional = datos.correo_institucional
    registrar_auditoria(sesion, actor, "PERSONA_EDITADA", "Persona", persona.id)
    return persona


def cambiar_rol(sesion: Session, persona_id: int, datos: CambioRol, actor: Persona) -> Persona:
    persona = _persona_bloqueada(sesion, persona_id)
    if datos.rol == persona.rol:
        return persona
    if datos.rol == Rol.ADMIN_INVENTARIO or (persona.es_admin and datos.rol == Rol.ESTUDIANTE):
        raise ErrorCasoUso(
            422, "La atribución administrativa corresponde a docentes o administrativos"
        )
    if (
        not persona.activo
        or not persona.cuenta
        or not persona.cuenta.activo
        or not persona.solicitante
    ):
        raise ErrorCasoUso(409, "El cambio requiere una persona con cuenta y solicitante activos")
    solicitante_id = persona.solicitante.id
    if datos.rol == Rol.ESTUDIANTE:
        cui_anterior = persona.cui
        cui = datos.cui or cui_anterior
        if not cui or not (datos.programa and datos.semestre):
            raise ErrorCasoUso(422, "Indica CUI, programa y semestre del estudiante")
        persona.cui = cui
        estudiante = sesion.get(PerfilEstudiante, solicitante_id)
        if estudiante is None:
            estudiante = PerfilEstudiante(persona_id=persona.id, solicitante_id=solicitante_id)
            sesion.add(estudiante)
        codigo_anterior = estudiante.codigo_universitario
        codigo_alternativo = codigo_anterior if codigo_anterior != cui_anterior else None
        estudiante.codigo_universitario = datos.codigo_estudiante or codigo_alternativo or cui
        estudiante.programa = datos.programa
        estudiante.semestre = datos.semestre
    elif datos.rol == Rol.DOCENTE:
        if not datos.codigo_docente or not datos.especialidad:
            raise ErrorCasoUso(422, "Indica código y especialidad del docente")
        docente = sesion.get(PerfilDocente, solicitante_id)
        if docente is None:
            docente = PerfilDocente(persona_id=persona.id, solicitante_id=solicitante_id)
            sesion.add(docente)
        docente.codigo_institucional = datos.codigo_docente
        docente.especialidad = datos.especialidad
        docente.departamento = persona.afiliacion
        docente.cargo = "Docente"
    else:
        personal = sesion.get(PersonalAdministrativo, solicitante_id)
        if personal is None:
            sesion.add(
                PersonalAdministrativo(
                    id_solicitante=solicitante_id,
                    id_persona=persona.id,
                    codigo_personal=persona.numero_documento,
                    departamento=persona.afiliacion,
                    cargo="Personal administrativo",
                )
            )
    anterior = persona.rol.value
    if datos.rol == Rol.ADMINISTRATIVO:
        _cancelar_reservas_abiertas(
            sesion, persona, actor, "Cambio a un rol que no admite reservas"
        )
    persona.rol = datos.rol
    invalidar_sesiones(sesion, persona.cuenta)
    registrar_auditoria(
        sesion,
        actor,
        "PERSONA_ROL_CAMBIADO",
        "Persona",
        persona.id,
        {"anterior": anterior, "nuevo": datos.rol.value, "motivo": datos.motivo},
    )
    return persona
