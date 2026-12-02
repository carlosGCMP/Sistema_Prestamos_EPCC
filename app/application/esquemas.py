from datetime import date, datetime
from typing import Annotated, Any

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    PlainSerializer,
    StringConstraints,
    field_validator,
    model_validator,
)

from app.core.reglas import DIAS_POR_ROL, MAXIMO_BIENES
from app.infrastructure.modelos import (
    EstadoPersona,
    EstadoPrestamo,
    EstadoReserva,
    EstadoUnidad,
    ModalidadUso,
    Rol,
    UnidadTiempo,
)


def identificador_texto(valor: int) -> str:
    return str(valor)


# PostgreSQL BIGINT supera la precisión numérica de JavaScript: enviarlo como texto.
Identificador = Annotated[
    int,
    Field(ge=1, le=9223372036854775807),
    PlainSerializer(identificador_texto, return_type=str),
]
TextoRecortado = Annotated[str, StringConstraints(strip_whitespace=True)]


class EsquemaAPI(BaseModel):
    """Los alias mantienen el contrato JSON mientras Python usa nombres en español."""

    model_config = ConfigDict(populate_by_name=True)


class EsquemaORM(EsquemaAPI):
    model_config = ConfigDict(from_attributes=True)


class RespuestaToken(EsquemaAPI):
    token_acceso: Annotated[str, Field(alias="access_token")]
    tipo_token: Annotated[str, Field(alias="token_type")] = "bearer"
    expira_en: Annotated[int, Field(alias="expires_in")]


class AltaPersona(EsquemaAPI):
    cui: str | None = Field(default=None, min_length=4, max_length=20)
    tipo_documento: Annotated[TextoRecortado, Field(alias="document_type")] = Field(
        min_length=2, max_length=20
    )
    numero_documento: Annotated[TextoRecortado, Field(alias="document_number")] = Field(
        min_length=2, max_length=20
    )
    nombres: Annotated[TextoRecortado | None, Field(alias="first_names")] = Field(
        default=None, min_length=1, max_length=100
    )
    apellidos: Annotated[TextoRecortado | None, Field(alias="last_names")] = Field(
        default=None, min_length=1, max_length=100
    )
    nombre_completo: Annotated[TextoRecortado | None, Field(alias="full_name")] = Field(
        default=None, min_length=3, max_length=100
    )
    telefono: Annotated[str | None, Field(alias="phone")] = Field(default=None, max_length=20)
    correo_institucional: Annotated[TextoRecortado, Field(alias="institutional_email")] = Field(
        min_length=5, max_length=150
    )
    rol: Annotated[Rol, Field(alias="role")]
    afiliacion: Annotated[TextoRecortado, Field(alias="school_affiliation")] = Field(
        min_length=2, max_length=100
    )
    fecha_inicio: Annotated[date, Field(alias="start_date")]
    fecha_fin: Annotated[date | None, Field(alias="end_date")] = None
    es_admin: Annotated[bool, Field(alias="is_admin")] = False
    usuario: Annotated[str, Field(alias="username")] = Field(min_length=3, max_length=50)
    contrasena: Annotated[str, Field(alias="password")] = Field(min_length=12, max_length=128)
    codigo_estudiante: Annotated[str | None, Field(alias="student_code")] = Field(
        default=None, min_length=1, max_length=20
    )
    programa: Annotated[TextoRecortado | None, Field(alias="program")] = Field(
        default=None, min_length=1, max_length=100
    )
    # La malla de Ciencia de la Computación de la EPCC comprende diez semestres.
    semestre: Annotated[int | None, Field(alias="semester")] = Field(default=None, ge=1, le=10)
    codigo_docente: Annotated[TextoRecortado | None, Field(alias="teacher_code")] = Field(
        default=None, min_length=1, max_length=20
    )
    especialidad: Annotated[TextoRecortado | None, Field(alias="specialty")] = Field(
        default=None, min_length=1, max_length=120
    )
    codigo_personal: Annotated[str | None, Field(alias="staff_code")] = Field(
        default=None, max_length=20
    )
    departamento: Annotated[str, Field(alias="department")] = Field(
        default="EPCC", min_length=1, max_length=100
    )
    cargo: Annotated[str, Field(alias="position")] = Field(
        default="Personal EPCC", min_length=1, max_length=100
    )

    @field_validator("cui", "codigo_estudiante", mode="before")
    @classmethod
    def limpiar_codigo(cls, valor: Any) -> Any:
        return (valor.strip() or None) if isinstance(valor, str) else valor

    @model_validator(mode="after")
    def validar_credenciales_y_perfil(self) -> "AltaPersona":
        if not (self.nombres and self.apellidos) and not self.nombre_completo:
            raise ValueError("Indica los nombres y apellidos")
        if self.rol == Rol.ADMIN_INVENTARIO:
            raise ValueError(
                "El administrador es una atribución de docente o personal administrativo"
            )
        if self.es_admin and self.rol not in (Rol.DOCENTE, Rol.ADMINISTRATIVO):
            raise ValueError("Solo docentes o personal administrativo pueden ser administradores")
        if self.fecha_fin is not None and self.fecha_fin <= self.fecha_inicio:
            raise ValueError("La fecha de fin debe ser posterior a la fecha de inicio")
        if self.rol == Rol.ESTUDIANTE and not self.cui:
            raise ValueError("El estudiante requiere CUI")
        if self.rol == Rol.ESTUDIANTE and not all((self.programa, self.semestre)):
            raise ValueError("El perfil de estudiante requiere programa y semestre")
        if self.rol == Rol.DOCENTE and not all((self.codigo_docente, self.especialidad)):
            raise ValueError("El perfil docente requiere código y especialidad")
        if self.rol in (Rol.ADMINISTRATIVO, Rol.ADMIN_INVENTARIO) and (
            self.codigo_estudiante or self.codigo_docente
        ):
            raise ValueError("El personal administrativo no usa perfil académico de solicitante")
        return self


class PersonaSalida(EsquemaORM):
    id: Identificador
    cui: str | None
    nombres: Annotated[str, Field(alias="first_names")]
    apellidos: Annotated[str, Field(alias="last_names")]
    nombre_completo: Annotated[str, Field(alias="full_name")]
    correo_institucional: Annotated[str, Field(alias="institutional_email")]
    rol: Annotated[Rol, Field(alias="role")]
    estado: Annotated[EstadoPersona, Field(alias="state")]
    es_admin: Annotated[bool, Field(alias="is_admin")]
    solicitante_id: Annotated[Identificador | None, Field(alias="applicant_id")] = None


class CuentaSalida(EsquemaORM):
    id: Identificador
    persona_id: Annotated[Identificador, Field(alias="person_id")]
    usuario: Annotated[str, Field(alias="username")]
    activo: Annotated[bool, Field(alias="active")]


class AltaCategoria(EsquemaAPI):
    tipo_bien_id: Annotated[Identificador, Field(alias="item_type_id")]
    nombre: Annotated[TextoRecortado, Field(alias="name")] = Field(min_length=2, max_length=100)
    descripcion: Annotated[str | None, Field(alias="description")] = None


class CategoriaSalida(EsquemaORM):
    id: Identificador
    tipo_bien_id: Annotated[Identificador, Field(alias="item_type_id")]
    nombre: Annotated[str, Field(alias="name")]
    descripcion: Annotated[str | None, Field(alias="description")]
    activo: Annotated[bool, Field(alias="active")]


class AltaTipoBien(EsquemaAPI):
    nombre: Annotated[TextoRecortado, Field(alias="name")] = Field(min_length=2, max_length=100)
    prestable: Annotated[bool, Field(alias="lendable")] = True


class TipoBienSalida(EsquemaORM):
    id: Identificador
    nombre: Annotated[str, Field(alias="name")]
    prestable: Annotated[bool, Field(alias="lendable")]
    activo: Annotated[bool, Field(alias="active")]


class AltaFichaBien(EsquemaAPI):
    categoria_id: Annotated[Identificador, Field(alias="category_id")]
    nombre: Annotated[TextoRecortado, Field(alias="name")] = Field(min_length=2, max_length=150)
    descripcion: Annotated[str | None, Field(alias="description")] = None
    caracteristicas: Annotated[dict[str, Any], Field(alias="attributes")] = Field(
        default_factory=dict
    )


class FichaBienSalida(EsquemaORM):
    id: Identificador
    tipo_bien_id: Annotated[Identificador, Field(alias="item_type_id")]
    categoria_id: Annotated[Identificador, Field(alias="category_id")]
    nombre: Annotated[str, Field(alias="name")]
    descripcion: Annotated[str | None, Field(alias="description")]
    caracteristicas: Annotated[dict[str, Any], Field(alias="attributes")]
    activo: Annotated[bool, Field(alias="active")]


class DatosUnidad(EsquemaAPI):
    model_config = ConfigDict(str_strip_whitespace=True)

    codigo_inventario: Annotated[str, Field(alias="inventory_code")] = Field(
        min_length=2, max_length=50
    )
    numero_serie: Annotated[str, Field(alias="serial_number")] = Field(
        default="", max_length=100, description="En blanco, se asigna una serie interna única."
    )
    fecha_adquisicion: Annotated[date | None, Field(alias="acquisition_date")] = None
    ubicacion: Annotated[str, Field(alias="location")] = Field(min_length=1, max_length=100)
    custodia: Annotated[str, Field(alias="custody")] = Field(
        default="Sin asignar", min_length=2, max_length=150
    )
    condicion: Annotated[str, Field(alias="condition")] = Field(
        default="Sin verificar", min_length=2, max_length=100
    )
    accesorios: Annotated[list[str], Field(alias="accessories")] = Field(default_factory=list)


class AltaUnidad(DatosUnidad):
    ficha_id: Annotated[Identificador, Field(alias="item_card_id")]


class AltaBienInventario(EsquemaAPI):
    bien: Annotated[AltaFichaBien, Field(alias="item")]
    unidad: Annotated[DatosUnidad, Field(alias="unit")]


class CambioEstadoUnidad(EsquemaAPI):
    model_config = ConfigDict(str_strip_whitespace=True)
    estado: Annotated[EstadoUnidad, Field(alias="state")]
    motivo: Annotated[str, Field(alias="reason")] = Field(min_length=5, max_length=300)


class EdicionPersona(EsquemaAPI):
    model_config = ConfigDict(str_strip_whitespace=True)
    nombres: Annotated[str, Field(alias="first_names")] = Field(min_length=1, max_length=100)
    apellidos: Annotated[str, Field(alias="last_names")] = Field(min_length=1, max_length=100)
    correo_institucional: Annotated[str, Field(alias="institutional_email")] = Field(
        min_length=5, max_length=150
    )


class CambioRol(EsquemaAPI):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    rol: Annotated[Rol, Field(alias="role")]
    motivo: Annotated[str, Field(alias="reason")] = Field(min_length=5, max_length=300)
    cui: str | None = Field(default=None, min_length=4, max_length=20)
    codigo_estudiante: Annotated[str | None, Field(alias="student_code")] = Field(
        default=None, min_length=1, max_length=20
    )
    programa: Annotated[str | None, Field(alias="program")] = Field(
        default=None, min_length=1, max_length=100
    )
    semestre: Annotated[int | None, Field(alias="semester")] = Field(default=None, ge=1, le=10)
    codigo_docente: Annotated[str | None, Field(alias="teacher_code")] = Field(
        default=None, min_length=1, max_length=20
    )
    especialidad: Annotated[str | None, Field(alias="specialty")] = Field(
        default=None, min_length=1, max_length=120
    )


class UnidadPublicaSalida(EsquemaORM):
    id: Identificador
    nombre_bien: Annotated[str, Field(alias="item_name")]
    ficha_id: Annotated[Identificador, Field(alias="item_card_id")]
    categoria_id: Annotated[Identificador, Field(alias="category_id")]
    tipo_bien_id: Annotated[Identificador, Field(alias="item_type_id")]
    codigo_inventario: Annotated[str, Field(alias="inventory_code")]
    ubicacion: Annotated[str, Field(alias="location")]
    condicion: Annotated[str, Field(alias="condition")]
    accesorios: Annotated[list[str], Field(alias="accessories")]
    estado: Annotated[EstadoUnidad, Field(alias="state")]


class UnidadSalida(UnidadPublicaSalida):
    numero_serie: Annotated[str, Field(alias="serial_number")]
    fecha_adquisicion: Annotated[date | None, Field(alias="acquisition_date")]
    custodia: Annotated[str, Field(alias="custody")]


class AltaPolitica(EsquemaAPI):
    model_config = ConfigDict(extra="forbid")
    nombre: Annotated[TextoRecortado, Field(alias="name")] = Field(min_length=2, max_length=120)
    rol: Annotated[Rol, Field(alias="role")]
    tipo_bien_id: Annotated[Identificador, Field(alias="item_type_id")]
    maximo_unidades: Annotated[int, Field(alias="max_units")] = Field(
        default=MAXIMO_BIENES, ge=1, le=MAXIMO_BIENES
    )
    duracion_maxima: Annotated[int, Field(alias="max_duration")] = Field(ge=1, le=7)
    unidad_duracion: Annotated[UnidadTiempo, Field(alias="duration_unit")] = UnidadTiempo.DIAS
    permitido: Annotated[bool, Field(alias="permitted")] = True
    vigente_desde: Annotated[datetime | None, Field(alias="valid_from")] = None
    vigente_hasta: Annotated[datetime | None, Field(alias="valid_until")] = None

    @model_validator(mode="after")
    def validar_limites(self) -> "AltaPolitica":
        if self.rol.value not in DIAS_POR_ROL:
            raise ValueError("Las políticas se aplican a estudiantes o docentes")
        if self.unidad_duracion != UnidadTiempo.DIAS:
            raise ValueError("La duración se indica en días corridos")
        if self.duracion_maxima > DIAS_POR_ROL[self.rol.value]:
            raise ValueError(
                f"El máximo para {self.rol.value.lower()} es {DIAS_POR_ROL[self.rol.value]} días"
            )
        return self


class PoliticaSalida(EsquemaORM):
    id: Identificador
    nombre: Annotated[str, Field(alias="name")]
    rol: Annotated[Rol | None, Field(alias="role")]
    tipo_bien_id: Annotated[Identificador | None, Field(alias="item_type_id")]
    version: int
    maximo_unidades: Annotated[int, Field(alias="max_units")]
    duracion_maxima: Annotated[int, Field(alias="max_duration")]
    unidad_duracion: Annotated[UnidadTiempo, Field(alias="duration_unit")]
    permitido: Annotated[bool, Field(alias="permitted")]
    vigente_desde: Annotated[datetime, Field(alias="valid_from")]
    vigente_hasta: Annotated[datetime | None, Field(alias="valid_until")]
    activo: Annotated[bool, Field(alias="active")]
    situacion: Annotated[str, Field(alias="status")]


class TurnoReserva(EsquemaAPI):
    inicio: Annotated[datetime, Field(alias="starts_at")]
    fin: Annotated[datetime, Field(alias="ends_at")]


class AnticipacionReserva(EsquemaAPI):
    minutos_anticipacion: Annotated[int, Field(alias="min_advance_minutes")]
    duracion_minima_minutos: Annotated[int, Field(alias="min_duration_minutes")]
    inicio_mas_temprano: Annotated[datetime, Field(alias="earliest_start")]


class SolicitudReserva(EsquemaAPI):
    unidad_id: Annotated[Identificador, Field(alias="unit_id")]
    inicio: Annotated[datetime, Field(alias="starts_at")]
    fin: Annotated[datetime, Field(alias="ends_at")]
    uso_previsto: Annotated[TextoRecortado, Field(alias="intended_use")] = Field(
        min_length=3, max_length=300
    )


class DecisionReserva(EsquemaAPI):
    confirmar: Annotated[bool, Field(alias="confirm")]
    motivo: Annotated[str | None, Field(alias="reason")] = Field(default=None, max_length=1000)
    retiro_inmediato: Annotated[bool, Field(alias="pickup_now")] = False


class ReservaSalida(EsquemaORM):
    id: Identificador
    solicitante_id: Annotated[Identificador, Field(alias="applicant_id")]
    nombre_solicitante: Annotated[str, Field(alias="applicant_name")]
    unidad_id: Annotated[Identificador, Field(alias="unit_id")]
    codigo_unidad: Annotated[str, Field(alias="unit_code")]
    nombre_unidad: Annotated[str, Field(alias="unit_name")]
    inicio: Annotated[datetime, Field(alias="starts_at")]
    fin: Annotated[datetime, Field(alias="ends_at")]
    uso_previsto: Annotated[str, Field(alias="intended_use")]
    estado: Annotated[EstadoReserva, Field(alias="state")]
    fase_operativa: Annotated[str, Field(alias="operational_state")]
    motivo_decision: Annotated[str | None, Field(alias="decision_reason")]


class AltaPrestamo(EsquemaAPI):
    model_config = ConfigDict(extra="forbid")
    reserva_origen_id: Annotated[Identificador, Field(alias="origin_reservation_id")]
    vencimiento: Annotated[datetime, Field(alias="due_at")]
    modalidad: Annotated[ModalidadUso, Field(alias="use_mode")]
    condicion_entrega: Annotated[TextoRecortado, Field(alias="delivered_condition")] = Field(
        min_length=2, max_length=200
    )
    accesorios_entregados: Annotated[list[str], Field(alias="delivered_accessories")] = Field(
        default_factory=list
    )
    observaciones: Annotated[str | None, Field(alias="notes")] = Field(default=None, max_length=300)


class RegistroDevolucion(EsquemaAPI):
    fecha_devolucion: Annotated[datetime | None, Field(alias="returned_at")] = None
    condicion: Annotated[TextoRecortado, Field(alias="condition")] = Field(
        min_length=2, max_length=100
    )
    accesorios: Annotated[list[str], Field(alias="accessories")] = Field(default_factory=list)
    destino: Annotated[EstadoUnidad, Field(alias="disposition")] = EstadoUnidad.DISPONIBLE


class PrestamoSalida(EsquemaORM):
    id: Identificador
    solicitante_id: Annotated[Identificador, Field(alias="applicant_id")]
    administrador_id: Annotated[Identificador, Field(alias="administrator_id")]
    unidad_id: Annotated[Identificador, Field(alias="unit_id")]
    reserva_origen_id: Annotated[Identificador | None, Field(alias="origin_reservation_id")]
    inicio: Annotated[datetime, Field(alias="starts_at")]
    vencimiento: Annotated[datetime, Field(alias="due_at")]
    modalidad: Annotated[ModalidadUso, Field(alias="use_mode")]
    estado: Annotated[EstadoPrestamo, Field(alias="state")]
    fecha_devolucion: Annotated[datetime | None, Field(alias="returned_at")]
    condicion_devolucion: Annotated[str | None, Field(alias="returned_condition")]
    codigo_unidad: Annotated[str, Field(alias="unit_code")]
    nombre_solicitante: Annotated[str, Field(alias="applicant_name")]
    nombre_administrador: Annotated[str, Field(alias="administrator_name")]
    minutos_retraso: Annotated[int, Field(alias="late_minutes")]
    condicion_entrega: Annotated[str, Field(alias="delivered_condition")]
    accesorios_entregados: Annotated[list[str], Field(alias="delivered_accessories")]
    accesorios_recibidos: Annotated[list[str] | None, Field(alias="returned_accessories")]
    politica_aplicada: Annotated[dict[str, Any], Field(alias="applied_policy")]


class BandejaPrestamos(EsquemaAPI):
    prestamos: Annotated[list[PrestamoSalida], Field(alias="loans")]
    total: int
    total_abiertos: Annotated[int, Field(alias="open_count")]
    total_vencidos: Annotated[int, Field(alias="overdue_count")]


class AmpliacionSalida(EsquemaORM):
    id: Identificador
    prestamo_id: Annotated[Identificador, Field(alias="loan_id")]
    numero: Annotated[int, Field(alias="sequence")]
    vencimiento_anterior: Annotated[datetime, Field(alias="previous_due_at")]
    nuevo_vencimiento: Annotated[datetime, Field(alias="new_due_at")]
    administrador_id: Annotated[Identificador, Field(alias="administrator_id")]
    fecha_autorizacion: Annotated[datetime, Field(alias="authorized_at")]


class AuditoriaSalida(EsquemaORM):
    id: Identificador
    actor_id: Identificador | None
    tipo_actor: Annotated[str, Field(alias="actor_type")]
    accion: Annotated[str, Field(alias="action")]
    tipo_entidad: Annotated[str, Field(alias="entity_type")]
    entidad_id: Annotated[str, Field(alias="entity_id")]
    resultado: Annotated[str, Field(alias="result")]
    detalles: Annotated[dict[str, Any], Field(alias="details")]
    fecha_evento: Annotated[datetime, Field(alias="occurred_at")]
