"""Casos de uso de personas y cuentas."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.application.comun import UseCaseError, ahora, audit
from app.application.reservas import cancel_reservation
from app.application.schemas import PersonCreate, PersonEdit, RoleChange
from app.core.security import hash_password
from app.infrastructure.modelos_sql import PersonalAdministrativo
from app.infrastructure.models import (
    Account,
    Administrador,
    Person,
    PersonState,
    Reservation,
    ReservationState,
    Role,
    Solicitante,
    StudentProfile,
    TeacherProfile,
)


def create_person(session: Session, data: PersonCreate, actor: Person | None) -> Person:
    person = Person(
        cui=data.cui,
        document_type=data.document_type,
        document_number=data.document_number,
        first_names=data.first_names or data.full_name,
        last_names=data.last_names or "",
        phone=data.phone,
        institutional_email=data.institutional_email,
        role=data.role,
        school_affiliation=data.school_affiliation,
        start_date=data.start_date,
        end_date=data.end_date,
    )
    session.add(person)
    session.flush()

    person.account = Account(
        person_id=person.id,
        username=data.username,
        password_hash=hash_password(data.password),
    )
    session.flush()
    person.applicant = Solicitante(person_id=person.id, account_id=person.account.id)
    if data.is_admin:
        person.account.administrator = Administrador(account_id=person.account.id)
    session.flush()
    if data.role == Role.STUDENT:
        session.add(
            StudentProfile(
                person_id=person.id,
                applicant_id=person.applicant.id,
                university_code=data.student_code or data.cui,
                program=data.program,
                semester=data.semester,
            )
        )
    elif data.role == Role.TEACHER:
        session.add(
            TeacherProfile(
                person_id=person.id,
                applicant_id=person.applicant.id,
                institutional_code=data.teacher_code,
                specialty=data.specialty,
                department=data.department,
                position=data.position,
            )
        )
    else:
        session.add(
            PersonalAdministrativo(
                id_solicitante=person.applicant.id,
                id_persona=person.id,
                codigo_personal=data.staff_code or data.document_number,
                departamento=data.department,
                cargo=data.position,
            )
        )
    audit(session, actor or person, "PERSONA_REGISTRADA", "Persona", person.id)
    return person


def _persona_bloqueada(session: Session, person_id: int) -> Person:
    person = session.scalar(
        select(Person)
        .where(Person.id == person_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if person is None:
        raise UseCaseError(404, "Persona no encontrada")
    return person


def deactivate_account(session: Session, person_id: int, actor: Person) -> Person:
    # Fijar el mismo orden de bloqueo evita que dos bajas simultáneas dejen cero administradores.
    administradores = list(
        session.scalars(
            select(Person)
            .where(
                Person.active.is_(True),
                Person.account.has((Account.status == "activa") & Account.administrator.has()),
            )
            .order_by(Person.id)
            .with_for_update()
        )
    )
    person = _persona_bloqueada(session, person_id)
    if person.active and person.is_admin and person.account and person.account.active:
        if len(administradores) <= 1:
            raise UseCaseError(409, "Debe quedar al menos un administrador activo")
    if not person.active:
        return person
    _cancelar_reservas_abiertas(session, person, actor, "Cuenta desactivada")
    person.state = PersonState.INACTIVE
    if person.account:
        person.account.active = False
        person.account.session_version += 1
    audit(session, actor, "PERSONA_DESACTIVADA", "Persona", person.id)
    return person


def _cancelar_reservas_abiertas(
    session: Session, person: Person, actor: Person, motivo: str
) -> None:
    if person.applicant is None:
        return
    ids = session.scalars(
        select(Reservation.id)
        .where(
            Reservation.applicant_id == person.applicant.id,
            Reservation.ends_at > ahora(),
            Reservation.state.in_((ReservationState.PENDING, ReservationState.CONFIRMED)),
        )
        .order_by(Reservation.id)
        .with_for_update()
    ).all()
    for ident in ids:
        cancel_reservation(session, ident, actor, motivo)


def editar_persona(session: Session, person_id: int, datos: PersonEdit, actor: Person) -> Person:
    person = _persona_bloqueada(session, person_id)
    person.first_names = datos.first_names
    person.last_names = datos.last_names
    person.institutional_email = datos.institutional_email
    audit(session, actor, "PERSONA_EDITADA", "Persona", person.id)
    return person


def cambiar_rol(session: Session, person_id: int, datos: RoleChange, actor: Person) -> Person:
    person = _persona_bloqueada(session, person_id)
    if datos.role == person.role:
        return person
    if datos.role == Role.INVENTORY_ADMIN or (person.is_admin and datos.role == Role.STUDENT):
        raise UseCaseError(
            422, "La atribución administrativa corresponde a docentes o administrativos"
        )
    if not person.active or not person.account or not person.account.active or not person.applicant:
        raise UseCaseError(409, "El cambio requiere una persona con cuenta y solicitante activos")
    solicitante_id = person.applicant.id
    if datos.role == Role.STUDENT:
        cui_anterior = person.cui
        cui = datos.cui or cui_anterior
        if not cui or not (datos.program and datos.semester):
            raise UseCaseError(422, "Indica CUI, programa y semestre del estudiante")
        person.cui = cui
        estudiante = session.get(StudentProfile, solicitante_id)
        if estudiante is None:
            estudiante = StudentProfile(person_id=person.id, applicant_id=solicitante_id)
            session.add(estudiante)
        codigo_anterior = estudiante.university_code
        codigo_alternativo = codigo_anterior if codigo_anterior != cui_anterior else None
        estudiante.university_code = datos.student_code or codigo_alternativo or cui
        estudiante.program = datos.program
        estudiante.semester = datos.semester
    elif datos.role == Role.TEACHER:
        if not datos.teacher_code or not datos.specialty:
            raise UseCaseError(422, "Indica código y especialidad del docente")
        docente = session.get(TeacherProfile, solicitante_id)
        if docente is None:
            docente = TeacherProfile(person_id=person.id, applicant_id=solicitante_id)
            session.add(docente)
        docente.institutional_code = datos.teacher_code
        docente.specialty = datos.specialty
        docente.department = person.school_affiliation
        docente.position = "Docente"
    else:
        personal = session.get(PersonalAdministrativo, solicitante_id)
        if personal is None:
            session.add(
                PersonalAdministrativo(
                    id_solicitante=solicitante_id,
                    id_persona=person.id,
                    codigo_personal=person.document_number,
                    departamento=person.school_affiliation,
                    cargo="Personal administrativo",
                )
            )
    anterior = person.role.value
    if datos.role == Role.ADMINISTRATIVE:
        _cancelar_reservas_abiertas(
            session, person, actor, "Cambio a un rol que no admite reservas"
        )
    person.role = datos.role
    person.account.session_version += 1
    audit(
        session,
        actor,
        "PERSONA_ROL_CAMBIADO",
        "Persona",
        person.id,
        {"anterior": anterior, "nuevo": datos.role.value, "motivo": datos.reason},
    )
    return person
