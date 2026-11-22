"""Datos ficticios para una instalación de evaluación, nunca para una base real."""

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from sqlalchemy.orm import Session

from app.application import academico, prestamos
from app.application import basic_use_cases as basicos
from app.application.comun import APERTURA, CIERRE, ZONA_LIMA, ahora, audit
from app.application.politicas import validar_reserva
from app.application.schemas import ItemCreate, LoanCreate, PersonCreate, ReturnCreate, UnitCreate
from app.application.schemas_academicos import MatriculaCrear, PeriodoCrear, RegistroAcademicoCrear
from app.infrastructure.modelos_sql import RegistroDeReserva
from app.infrastructure.models import (
    Person,
    PhysicalUnit,
    Reservation,
    ReservationState,
    Role,
    UseMode,
)

# Credenciales PÚBLICAS y exclusivas para esta demo local. Se almacenan con Argon2.
CLAVE_ADMIN_DEMO = "contra123456"
CLAVE_DEMO = "SoloDemo-EPCC-2026!"
USUARIOS_DEMO = ("admin", "demo_estudiante1", "demo_estudiante2", "demo_docente")
DOCENTES_ADICIONALES = tuple(f"demo_docente{n}" for n in range(2, 6))
USUARIOS_EVALUACION = (*USUARIOS_DEMO, *DOCENTES_ADICIONALES, "demo_administrativo")


def _crear_personas(sesion: Session, fecha: date, evaluacion: bool) -> list[Person]:
    personas: list[Person] = []
    perfiles = [
        ("Administración", Role.ADMINISTRATIVE),
        ("Estudiante Uno", Role.STUDENT),
        ("Estudiante Dos", Role.STUDENT),
        ("Docente", Role.TEACHER),
    ]
    usuarios = USUARIOS_EVALUACION if evaluacion else USUARIOS_DEMO
    if evaluacion:
        perfiles.extend((f"Docente {n}", Role.TEACHER) for n in range(2, 6))
        perfiles.append(("Personal administrativo", Role.ADMINISTRATIVE))
    for numero, ((nombre, rol), usuario) in enumerate(
        zip(perfiles, usuarios, strict=True), start=1
    ):
        estudiante = rol == Role.STUDENT
        datos = PersonCreate(
            document_type="DEMO",
            document_number=f"DEMO-{numero:04}",
            first_names=nombre,
            last_names="Demostración",
            cui=f"DEMO-CUI-{numero}" if estudiante else None,
            institutional_email=f"{usuario}@example.test",
            role=rol,
            is_admin=numero == 1,
            school_affiliation="EPCC",
            start_date=fecha,
            username=usuario,
            password=CLAVE_ADMIN_DEMO if numero == 1 else CLAVE_DEMO,
            student_code=f"DEMO-EST-{numero}" if estudiante else None,
            program="Ciencia de la Computación" if estudiante else None,
            semester=5 if estudiante else None,
            teacher_code=f"DEMO-DOC-{numero - 3:02}" if rol == Role.TEACHER else None,
            specialty="Computación" if rol == Role.TEACHER else None,
        )
        persona = basicos.create_person(sesion, datos, personas[0] if personas else None)
        personas.append(persona)
    return personas


def _crear_inventario(sesion: Session, admin: Person, evaluacion: bool) -> list[PhysicalUnit]:
    unidades: list[PhysicalUnit] = []
    adicionales: list[PhysicalUnit] = []
    for nombre, prefijo, cantidad, accesorios in [
        ("Laptops", "LAP", 4, ["Cargador"]),
        ("Proyectores", "PRO", 2, ["Cable HDMI", "Control"]),
    ]:
        tipo = basicos.new_item_type(sesion, f"DEMO - {nombre}", True, admin)
        categoria = basicos.new_category(sesion, f"{nombre} de demostración", None, admin, tipo.id)
        total = cantidad + 7 if evaluacion else cantidad
        for numero in range(1, total + 1):
            codigo = f"DEMO-{prefijo}-{numero:03}"
            ficha = basicos.new_item(
                sesion,
                ItemCreate(
                    category_id=categoria.id,
                    name=f"{nombre} demo {numero}",
                    description="Bien ficticio para evaluación; no representa inventario real.",
                    attributes={"Uso": "Demostración"},
                ),
                admin,
            )
            destino = unidades if numero <= cantidad else adicionales
            destino.append(
                basicos.new_unit(
                    sesion,
                    UnitCreate(
                        item_card_id=ficha.id,
                        inventory_code=codigo,
                        serial_number=f"SERIE-{codigo}",
                        location="Laboratorio de demostración",
                        custody="Administración demo",
                        condition="Bueno",
                        accessories=accesorios,
                    ),
                    admin,
                )
            )
    return unidades + adicionales


def _reserva_en_curso(
    sesion: Session,
    persona: Person,
    unidad: PhysicalUnit,
    admin: Person,
    inicio: datetime,
    fin: datetime,
) -> Reservation:
    """Fotografía de una aprobación ficticia previa, útil para entregar hoy.

    Solo el cargador crea esta reserva ya iniciada. La API conserva su prohibición
    de solicitar o confirmar en el pasado; no se altera el reloj del aplicativo.
    """
    politica = validar_reserva(sesion, persona, unidad, inicio, fin)
    assert persona.applicant is not None
    reserva = Reservation(
        applicant_id=persona.applicant.id,
        unit_id=unidad.id,
        starts_at=inicio,
        ends_at=fin,
        intended_use="Demostración: reserva aprobada antes del inicio",
        state=ReservationState.CONFIRMED,
    )
    sesion.add(reserva)
    sesion.flush()
    sesion.add(
        RegistroDeReserva(
            id_solicitud=reserva.id,
            id_solicitante=reserva.applicant_id,
            id_unidad_fisica=unidad.id,
            fecha_reserva=inicio,
            fecha_expiracion=fin,
            estado=ReservationState.CONFIRMED.value,
        )
    )
    audit(
        sesion,
        admin,
        "RESERVA_CONFIRMADA",
        "SolicitudDeReserva",
        reserva.id,
        {"politica": politica, "demostracion": True},
    )
    return reserva


def _dia_laboral(dia: date, paso: int) -> date:
    while dia.weekday() >= 5:
        dia += timedelta(days=paso)
    return dia


def crear_datos(sesion: Session, *, evaluacion: bool = False) -> None:
    """El llamador garantiza una base vacía y confirma todo en una sola transacción."""
    instante = ahora().astimezone(ZONA_LIMA)
    hoy = instante.date()
    apertura = datetime.combine(hoy, APERTURA, ZONA_LIMA)
    cierre = datetime.combine(hoy, CIERRE, ZONA_LIMA)
    dia_anterior = _dia_laboral(hoy - timedelta(days=1), -1)
    dia_siguiente = _dia_laboral(hoy + timedelta(days=1), 1)
    historico = datetime.combine(dia_anterior, APERTURA, ZONA_LIMA).astimezone(UTC)
    siguiente = datetime.combine(dia_siguiente, APERTURA, ZONA_LIMA).astimezone(UTC)
    admin, estudiante1, estudiante2, docente, *adicionales = _crear_personas(
        sesion, dia_anterior, evaluacion
    )
    unidades = _crear_inventario(sesion, admin, evaluacion)

    # El tope de 72 horas puede caer en fin de semana. Usar el último día hábil.
    tope = _dia_laboral((historico + timedelta(days=3)).astimezone(ZONA_LIMA).date(), -1)
    vencimiento = min(
        siguiente + timedelta(hours=2),
        datetime.combine(tope, APERTURA, ZONA_LIMA).astimezone(UTC),
    )
    entregas = [
        (estudiante1, unidades[0], vencimiento, False),
        (estudiante2, unidades[4], historico + timedelta(hours=2), True),
    ]
    if evaluacion:
        fin_docente = siguiente + timedelta(hours=2)
        entregas.extend(
            (persona, unidad, fin_docente, False)
            for persona, unidad in zip(adicionales[:4], unidades[6:10], strict=True)
        )
    for persona, unidad, fin, devolver in entregas:
        reserva = _reserva_en_curso(sesion, persona, unidad, admin, historico, fin)
        prestamo = prestamos.entregar(
            sesion,
            LoanCreate(
                origin_reservation_id=reserva.id,
                due_at=reserva.ends_at,
                use_mode=UseMode.TAKE_HOME,
                delivered_condition="Bueno",
                delivered_accessories=unidad.accessories,
                notes="Entrega ficticia de demostración",
            ),
            admin,
            instante=historico,
        )
        if devolver:
            prestamos.devolver(
                sesion,
                prestamo.id,
                ReturnCreate(
                    condition="Bueno",
                    accessories=unidad.accessories,
                ),
                admin,
                instante=historico + timedelta(hours=1),
            )

    # Si la oficina está cerrada, la entrega queda programada para el siguiente turno.
    if hoy.weekday() < 5 and instante < cierre:
        inicio = apertura.astimezone(UTC)
        fin = cierre.astimezone(UTC)
    else:
        inicio = siguiente
        fin = siguiente + timedelta(hours=3)
    _reserva_en_curso(sesion, estudiante1, unidades[1], admin, inicio, fin)
    basicos.create_reservation(
        sesion,
        estudiante2,
        unidades[2].id,
        siguiente + timedelta(hours=2),
        siguiente + timedelta(hours=4),
        "Demostración: solicitud pendiente de aprobación",
    )
    futura = basicos.create_reservation(
        sesion,
        docente,
        unidades[3].id,
        siguiente,
        siguiente + timedelta(days=7),
        "Demostración: reserva docente de siete días",
    )
    basicos.decide_reservation(sesion, futura.id, admin, True, None)

    periodo = academico.crear_periodo(
        sesion,
        PeriodoCrear(
            nombre_semestre=f"{instante.year}-DEMO",
            fecha_inicio=date(instante.year, 1, 1),
            fecha_fin=date(instante.year, 12, 31),
        ),
        admin,
    )
    for estudiante in (estudiante1, estudiante2):
        academico.guardar_registro(
            sesion,
            RegistroAcademicoCrear(
                persona_id=estudiante.id,
                situacion="MATRICULADO",
                periodo=periodo.nombre_semestre,
                promedio_acumulado=Decimal("15.50"),
                creditos_aprobados=90,
                creditos_cursando=20,
            ),
            admin,
        )
        academico.registrar_matricula(
            sesion,
            MatriculaCrear(
                persona_id=estudiante.id,
                id_semestre=periodo.id_semestre,
            ),
            admin,
        )
    sesion.flush()
