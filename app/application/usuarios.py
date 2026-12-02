"""Casos de uso de personas y cuentas."""

from re import fullmatch, sub
from unicodedata import normalize

from sqlalchemy import delete, false, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.application.comun import ErrorCasoUso, ahora, registrar_auditoria
from app.application.esquemas import (
    PROGRAMA_EPCC,
    AltaPersona,
    CambioRol,
    EdicionPersona,
    RegistroPersona,
)
from app.application.reservas import cancelar_reserva
from app.core.seguridad import calcular_hash_contrasena, invalidar_sesiones
from app.infrastructure.modelos import (
    Administrador,
    AmpliacionPrestamo,
    Cuenta,
    EstadoPersona,
    EstadoReserva,
    EventoAuditoria,
    FichaBien,
    InformacionAcademica,
    PerfilDocente,
    PerfilEstudiante,
    Persona,
    Prestamo,
    Reserva,
    Rol,
    Solicitante,
)
from app.infrastructure.modelos_sql import (
    Incidencia,
    MatriculaRealizada,
    PersonalAdministrativo,
    RegistroDeReserva,
)


def _normalizar_nombre(valor: str) -> str:
    letras = sub(r"[\u0300-\u036f\s'’\-]", "", normalize("NFD", valor.lower()))
    if not fullmatch(r"[a-z]+", letras):
        raise ErrorCasoUso(422, "Indica nombres y dos apellidos válidos para calcular el correo")
    return letras


def registrar_persona(sesion: Session, datos: RegistroPersona, actor: Persona) -> Persona:
    apellidos = f"{datos.primer_apellido} {datos.segundo_apellido}"
    if len(apellidos) > 100:
        raise ErrorCasoUso(422, "Los dos apellidos juntos no pueden superar 100 caracteres")
    inicial = _normalizar_nombre(datos.nombres.split()[0])[0]
    primero = _normalizar_nombre(datos.primer_apellido)
    segundo = _normalizar_nombre(datos.segundo_apellido)[0]
    local = inicial + primero + segundo
    if len(local) > 64:
        raise ErrorCasoUso(422, "El primer apellido es demasiado largo para generar el correo")
    correo = f"{local}@unsa.edu.pe"
    duplicado = "El correo institucional calculado ya existe. Revisa los nombres y apellidos."
    if sesion.scalar(select(Persona.id).where(func.lower(Persona.correo_institucional) == correo)):
        raise ErrorCasoUso(409, duplicado)
    alta = AltaPersona.model_validate(
        {
            **datos.model_dump(exclude={"primer_apellido", "segundo_apellido"}),
            "apellidos": apellidos,
            "correo_institucional": correo,
        }
    )
    try:
        return crear_persona(sesion, alta, actor)
    except IntegrityError as error:
        # La restricción de correo también cubre dos altas simultáneas.
        restriccion = getattr(getattr(error.orig, "diag", None), "constraint_name", None)
        if restriccion == "persona_correo_key" or "UNIQUE constraint failed: persona.correo" in str(
            error.orig
        ):
            raise ErrorCasoUso(409, duplicado) from error
        raise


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
                programa=PROGRAMA_EPCC,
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


def _bloquear_administradores_activos(sesion: Session) -> set[int]:
    # Fijar el mismo orden de bloqueo evita que dos bajas simultáneas dejen cero administradores.
    return set(
        sesion.scalars(
            select(Persona.id)
            .where(
                Persona.activo.is_(True),
                Persona.cuenta.has((Cuenta.situacion == "activa") & Cuenta.administrador.has()),
            )
            .order_by(Persona.id)
            .with_for_update()
        )
    )


def _validar_ultimo_administrador(persona_id: int, administradores: set[int]) -> None:
    if administradores == {persona_id}:
        raise ErrorCasoUso(409, "Debe quedar al menos un administrador activo")


def desactivar_cuenta(sesion: Session, persona_id: int, actor: Persona) -> Persona:
    administradores = _bloquear_administradores_activos(sesion)
    persona = _persona_bloqueada(sesion, persona_id)
    _validar_ultimo_administrador(persona.id, administradores)
    if not persona.activo and (persona.cuenta is None or not persona.cuenta.activo):
        return persona
    _cancelar_reservas_abiertas(sesion, persona, actor, "Cuenta desactivada")
    persona.estado = EstadoPersona.INACTIVA
    if persona.cuenta:
        persona.cuenta.activo = False
        invalidar_sesiones(sesion, persona.cuenta)
    registrar_auditoria(sesion, actor, "PERSONA_DESACTIVADA", "Persona", persona.id)
    return persona


def activar_cuenta(sesion: Session, persona_id: int, actor: Persona) -> Persona:
    persona = _persona_bloqueada(sesion, persona_id)
    cuenta = persona.cuenta
    if cuenta is None:
        raise ErrorCasoUso(409, "La persona no tiene una cuenta que se pueda activar")
    if not (persona.activo and cuenta.activo):
        persona.estado = EstadoPersona.ACTIVA
        cuenta.activo = True
        invalidar_sesiones(sesion, cuenta)
        registrar_auditoria(sesion, actor, "PERSONA_ACTIVADA", "Persona", persona.id)
    return persona


def eliminar_persona(sesion: Session, persona_id: int, actor: Persona) -> None:
    if persona_id == actor.id:
        raise ErrorCasoUso(409, "No puedes eliminar tu cuenta mientras estás en sesión")
    administradores = _bloquear_administradores_activos(sesion)
    if actor.id not in administradores:
        raise ErrorCasoUso(403, "La cuenta administradora dejó de estar activa")
    persona = _persona_bloqueada(sesion, persona_id)
    _validar_ultimo_administrador(persona.id, administradores)
    cuenta = persona.cuenta
    administrador = cuenta.administrador if cuenta else None
    solicitante_id = persona.solicitante_id
    prestamo_como_admin = (
        Prestamo.administrador_id == administrador.id if administrador else false()
    )
    if (
        sesion.scalar(
            select(Prestamo.id)
            .where(or_(Prestamo.solicitante_id == solicitante_id, prestamo_como_admin))
            .limit(1)
        )
        is not None
    ):
        motivo = "tiene historial de préstamos (incluidas las sanciones asociadas)"
    elif (
        administrador
        and sesion.scalar(
            select(AmpliacionPrestamo.id)
            .where(AmpliacionPrestamo.administrador_id == administrador.id)
            .limit(1)
        )
        is not None
    ):
        motivo = "autorizó ampliaciones de préstamos"
    elif solicitante_id is not None and (
        sesion.scalar(select(Reserva.id).where(Reserva.solicitante_id == solicitante_id).limit(1))
        is not None
        or sesion.scalar(
            select(RegistroDeReserva.id_reserva)
            .where(RegistroDeReserva.id_solicitante == solicitante_id)
            .limit(1)
        )
        is not None
    ):
        motivo = "tiene historial de reservas"
    elif (
        cuenta
        and sesion.scalar(
            select(EventoAuditoria.id).where(EventoAuditoria.actor_id == cuenta.id).limit(1)
        )
        is not None
    ):
        motivo = "figura como responsable de operaciones de auditoría"
    elif sesion.scalar(
        select(InformacionAcademica.id)
        .where(InformacionAcademica.persona_id == persona.id)
        .limit(1)
    ) is not None or (
        solicitante_id is not None
        and sesion.scalar(
            select(MatriculaRealizada.id_matricula)
            .where(MatriculaRealizada.id_solicitante == solicitante_id)
            .limit(1)
        )
        is not None
    ):
        motivo = "tiene historial académico"
    elif (
        solicitante_id is not None
        and sesion.scalar(
            select(FichaBien.id).where(FichaBien.solicitante_id == solicitante_id).limit(1)
        )
        is not None
    ):
        motivo = "es responsable de fichas de inventario"
    elif (
        sesion.scalar(
            select(Incidencia.id_incidencia)
            .where(
                or_(
                    Incidencia.id_solicitante == solicitante_id,
                    Incidencia.id_administrador == administrador.id if administrador else false(),
                )
            )
            .limit(1)
        )
        is not None
    ):
        motivo = "tiene incidencias registradas"
    else:
        motivo = None
    if motivo:
        raise ErrorCasoUso(409, f"No se puede eliminar: {motivo}. Usa Desactivar para conservarlo.")

    # Se retiran solo filas que componen la cuenta; las claves foráneas protegen otros vínculos.
    try:
        for perfil in (PerfilEstudiante, PerfilDocente):
            sesion.execute(delete(perfil).where(perfil.persona_id == persona.id))
        sesion.execute(
            delete(PersonalAdministrativo).where(PersonalAdministrativo.id_persona == persona.id)
        )
        if administrador:
            sesion.execute(delete(Administrador).where(Administrador.id == administrador.id))
        sesion.execute(delete(Solicitante).where(Solicitante.persona_id == persona.id))
        if cuenta:
            sesion.execute(delete(Cuenta).where(Cuenta.id == cuenta.id))
        sesion.execute(delete(Persona).where(Persona.id == persona.id))
    except IntegrityError as error:
        raise ErrorCasoUso(
            409, "La persona tiene otros registros vinculados. Usa Desactivar para conservarlos."
        ) from error
    registrar_auditoria(sesion, actor, "PERSONA_ELIMINADA", "Persona", persona_id)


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
        if not cui or datos.semestre is None:
            raise ErrorCasoUso(422, "Indica CUI y semestre del estudiante")
        persona.cui = cui
        estudiante = sesion.get(PerfilEstudiante, solicitante_id)
        if estudiante is None:
            estudiante = PerfilEstudiante(
                persona_id=persona.id, solicitante_id=solicitante_id, programa=PROGRAMA_EPCC
            )
            sesion.add(estudiante)
        codigo_anterior = estudiante.codigo_universitario
        codigo_alternativo = codigo_anterior if codigo_anterior != cui_anterior else None
        estudiante.codigo_universitario = datos.codigo_estudiante or codigo_alternativo or cui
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
