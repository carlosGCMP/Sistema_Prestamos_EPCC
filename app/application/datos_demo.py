"""Datos ficticios para una instalación de evaluación, nunca para una base real."""

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from sqlalchemy.orm import Session

from app.application import academico, catalogo, prestamos, reservas, usuarios
from app.application.comun import APERTURA, CIERRE, ZONA_LIMA, ahora, registrar_auditoria
from app.application.esquemas import (
    AltaFichaBien,
    AltaPersona,
    AltaPrestamo,
    AltaUnidad,
    RegistroDevolucion,
)
from app.application.esquemas_academicos import MatriculaCrear, PeriodoCrear, RegistroAcademicoCrear
from app.application.politicas import validar_reserva
from app.infrastructure.modelos import (
    EstadoReserva,
    ModalidadUso,
    Persona,
    Reserva,
    Rol,
    UnidadFisica,
)
from app.infrastructure.modelos_sql import RegistroDeReserva

# Credenciales PÚBLICAS y exclusivas para esta demo local. Se almacenan con Argon2.
CLAVE_ADMIN_DEMO = "contra123456"
CLAVE_DEMO = "SoloDemo-EPCC-2026!"
USUARIOS_DEMO = ("admin", "demo_estudiante1", "demo_estudiante2", "demo_docente")
DOCENTES_ADICIONALES = tuple(f"demo_docente{n}" for n in range(2, 6))
USUARIOS_EVALUACION = (*USUARIOS_DEMO, *DOCENTES_ADICIONALES, "demo_administrativo")


def _crear_personas(sesion: Session, fecha: date, evaluacion: bool) -> list[Persona]:
    personas: list[Persona] = []
    perfiles = [
        ("Administración", Rol.ADMINISTRATIVO),
        ("Estudiante Uno", Rol.ESTUDIANTE),
        ("Estudiante Dos", Rol.ESTUDIANTE),
        ("Docente", Rol.DOCENTE),
    ]
    nombres_usuario = USUARIOS_EVALUACION if evaluacion else USUARIOS_DEMO
    if evaluacion:
        perfiles.extend((f"Docente {n}", Rol.DOCENTE) for n in range(2, 6))
        perfiles.append(("Personal administrativo", Rol.ADMINISTRATIVO))
    for numero, ((nombre, rol), usuario) in enumerate(
        zip(perfiles, nombres_usuario, strict=True), start=1
    ):
        estudiante = rol == Rol.ESTUDIANTE
        datos = AltaPersona(
            tipo_documento="DEMO",
            numero_documento=f"DEMO-{numero:04}",
            nombres=nombre,
            apellidos="Demostración",
            cui=f"DEMO-CUI-{numero}" if estudiante else None,
            correo_institucional=f"{usuario}@example.test",
            rol=rol,
            es_admin=numero == 1,
            afiliacion="EPCC",
            fecha_inicio=fecha,
            usuario=usuario,
            contrasena=CLAVE_ADMIN_DEMO if numero == 1 else CLAVE_DEMO,
            codigo_estudiante=f"DEMO-EST-{numero}" if estudiante else None,
            programa="Ciencia de la Computación" if estudiante else None,
            semestre=5 if estudiante else None,
            codigo_docente=f"DEMO-DOC-{numero - 3:02}" if rol == Rol.DOCENTE else None,
            especialidad="Computación" if rol == Rol.DOCENTE else None,
        )
        persona = usuarios.crear_persona(sesion, datos, personas[0] if personas else None)
        personas.append(persona)
    return personas


def _crear_inventario(sesion: Session, admin: Persona, evaluacion: bool) -> list[UnidadFisica]:
    unidades: list[UnidadFisica] = []
    adicionales: list[UnidadFisica] = []
    for nombre, prefijo, cantidad, accesorios in [
        ("Laptops", "LAP", 4, ["Cargador"]),
        ("Proyectores", "PRO", 2, ["Cable HDMI", "Control"]),
    ]:
        tipo = catalogo.crear_tipo_bien(sesion, f"DEMO - {nombre}", True, admin)
        categoria = catalogo.crear_categoria(
            sesion, f"{nombre} de demostración", None, admin, tipo.id
        )
        total = cantidad + 7 if evaluacion else cantidad
        for numero in range(1, total + 1):
            codigo = f"DEMO-{prefijo}-{numero:03}"
            ficha = catalogo.crear_ficha(
                sesion,
                AltaFichaBien(
                    categoria_id=categoria.id,
                    nombre=f"{nombre} demo {numero}",
                    descripcion="Bien ficticio para evaluación; no representa inventario real.",
                    caracteristicas={"Uso": "Demostración"},
                ),
                admin,
            )
            destino = unidades if numero <= cantidad else adicionales
            destino.append(
                catalogo.crear_unidad(
                    sesion,
                    AltaUnidad(
                        ficha_id=ficha.id,
                        codigo_inventario=codigo,
                        numero_serie=f"SERIE-{codigo}",
                        ubicacion="Laboratorio de demostración",
                        custodia="Administración demo",
                        condicion="Bueno",
                        accesorios=accesorios,
                    ),
                    admin,
                )
            )
    return unidades + adicionales


def _reserva_en_curso(
    sesion: Session,
    persona: Persona,
    unidad: UnidadFisica,
    admin: Persona,
    inicio: datetime,
    fin: datetime,
) -> Reserva:
    """Fotografía de una aprobación ficticia previa, útil para entregar hoy.

    Solo el cargador crea esta reserva ya iniciada. La API conserva su prohibición
    de solicitar o confirmar en el pasado; no se altera el reloj del aplicativo.
    """
    politica = validar_reserva(sesion, persona, unidad, inicio, fin)
    assert persona.solicitante is not None
    reserva = Reserva(
        solicitante_id=persona.solicitante.id,
        unidad_id=unidad.id,
        inicio=inicio,
        fin=fin,
        uso_previsto="Demostración: reserva aprobada antes del inicio",
        estado=EstadoReserva.CONFIRMADA,
    )
    sesion.add(reserva)
    sesion.flush()
    sesion.add(
        RegistroDeReserva(
            id_solicitud=reserva.id,
            id_solicitante=reserva.solicitante_id,
            id_unidad_fisica=unidad.id,
            fecha_reserva=inicio,
            fecha_expiracion=fin,
            estado=EstadoReserva.CONFIRMADA.value,
        )
    )
    registrar_auditoria(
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
            AltaPrestamo(
                reserva_origen_id=reserva.id,
                vencimiento=reserva.fin,
                modalidad=ModalidadUso.RETIRO,
                condicion_entrega="Bueno",
                accesorios_entregados=unidad.accesorios,
                observaciones="Entrega ficticia de demostración",
            ),
            admin,
            instante=historico,
        )
        if devolver:
            prestamos.devolver(
                sesion,
                prestamo.id,
                RegistroDevolucion(
                    condicion="Bueno",
                    accesorios=unidad.accesorios,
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
    reservas.solicitar_reserva(
        sesion,
        estudiante2,
        unidades[2].id,
        siguiente + timedelta(hours=2),
        siguiente + timedelta(hours=4),
        "Demostración: solicitud pendiente de aprobación",
    )
    futura = reservas.solicitar_reserva(
        sesion,
        docente,
        unidades[3].id,
        siguiente,
        siguiente + timedelta(days=7),
        "Demostración: reserva docente de siete días",
    )
    reservas.decidir_reserva(sesion, futura.id, admin, True, None)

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
