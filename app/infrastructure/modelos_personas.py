from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    ForeignKey,
    Identity,
    Integer,
    Numeric,
    String,
    case,
    func,
)
from sqlalchemy.ext.hybrid import hybrid_property
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql.elements import ColumnElement

from app.infrastructure.base_datos import Base
from app.infrastructure.modelos_tipos import (
    IDENTIFICADOR,
    EstadoPersona,
    FechaHoraUTC,
    Rol,
    tipo_enumerado,
)


class Persona(Base):
    __tablename__ = "persona"
    __table_args__ = (
        CheckConstraint("fecha_fin IS NULL OR fecha_fin > fecha_inicio", name="ck_fechas_persona"),
    )
    id: Mapped[int] = mapped_column("id_persona", IDENTIFICADOR, Identity(), primary_key=True)
    nombres: Mapped[str] = mapped_column("nombres", String(100))
    apellidos: Mapped[str] = mapped_column("apellidos", String(100), default="")
    cui: Mapped[str | None] = mapped_column(String(20), unique=True)
    tipo_documento: Mapped[str] = mapped_column("tipo_documento", String(20))
    numero_documento: Mapped[str] = mapped_column("documento_identidad", String(20), unique=True)
    correo_institucional: Mapped[str] = mapped_column("correo", String(150), unique=True)
    telefono: Mapped[str | None] = mapped_column("telefono", String(20))
    activo: Mapped[bool] = mapped_column("activo", Boolean, default=True)
    rol: Mapped[Rol] = mapped_column("rol", tipo_enumerado(Rol, "rol_persona"))
    afiliacion: Mapped[str] = mapped_column("afiliacion", String(100))
    fecha_inicio: Mapped[date] = mapped_column("fecha_inicio", Date)
    fecha_fin: Mapped[date | None] = mapped_column("fecha_fin", Date)
    fecha_registro: Mapped[datetime] = mapped_column(
        "fecha_creacion", FechaHoraUTC(), server_default=func.now()
    )
    cuenta: Mapped[Cuenta | None] = relationship(back_populates="persona", uselist=False)
    solicitante: Mapped[Solicitante | None] = relationship(back_populates="persona", uselist=False)
    perfil_estudiante: Mapped[PerfilEstudiante | None] = relationship(uselist=False)
    perfil_docente: Mapped[PerfilDocente | None] = relationship(uselist=False)
    informacion_academica: Mapped[InformacionAcademica | None] = relationship(uselist=False)

    @hybrid_property
    def nombre_completo(self) -> str:
        return f"{self.nombres} {self.apellidos}".strip()

    @nombre_completo.inplace.setter
    def _nombre_completo(self, valor: str) -> None:
        # Compatibilidad: no inventar apellidos al recibir un nombre sin desglosar.
        self.nombres, self.apellidos = valor, ""

    @nombre_completo.inplace.expression
    @classmethod
    def _expresion_nombre(cls) -> ColumnElement[str]:
        return func.trim(cls.nombres + " " + cls.apellidos)

    @hybrid_property
    def estado(self) -> EstadoPersona:
        return EstadoPersona.ACTIVA if self.activo else EstadoPersona.INACTIVA

    @estado.inplace.setter
    def _estado(self, valor: EstadoPersona) -> None:
        self.activo = valor == EstadoPersona.ACTIVA

    @estado.inplace.expression
    @classmethod
    def _expresion_estado(cls) -> ColumnElement[str]:
        return case(
            (cls.activo.is_(True), EstadoPersona.ACTIVA.value), else_=EstadoPersona.INACTIVA.value
        )

    @property
    def es_admin(self) -> bool:
        return self.cuenta is not None and self.cuenta.administrador is not None

    @property
    def cuenta_activa(self) -> bool | None:
        return self.cuenta.activo if self.cuenta else None

    @property
    def solicitante_id(self) -> int | None:
        return self.solicitante.id if self.solicitante else None


class Cuenta(Base):
    __tablename__ = "cuenta"
    id: Mapped[int] = mapped_column("id_cuenta", IDENTIFICADOR, Identity(), primary_key=True)
    persona_id: Mapped[int] = mapped_column(
        "id_persona", ForeignKey("persona.id_persona"), unique=True
    )
    usuario: Mapped[str] = mapped_column("nombre_usuario", String(50), unique=True)
    hash_contrasena: Mapped[str] = mapped_column("contrasena_hash", String(255))
    situacion: Mapped[str] = mapped_column("estado", String(20), default="activa")
    version_sesion: Mapped[int] = mapped_column("version_sesion", Integer, default=0)
    ultimo_acceso: Mapped[datetime | None] = mapped_column("ultimo_acceso", FechaHoraUTC())
    fecha_registro: Mapped[datetime] = mapped_column(
        "fecha_creacion", FechaHoraUTC(), server_default=func.now()
    )
    persona: Mapped[Persona] = relationship(back_populates="cuenta")
    administrador: Mapped[Administrador | None] = relationship(uselist=False)

    @property
    def activo(self) -> bool:
        return self.situacion == "activa"

    @activo.setter
    def activo(self, valor: bool) -> None:
        self.situacion = "activa" if valor else "inactiva"


class Solicitante(Base):
    """Identidad del solicitante; las credenciales pertenecen solamente a cuenta."""

    __tablename__ = "solicitante"
    id: Mapped[int] = mapped_column("id_solicitante", IDENTIFICADOR, Identity(), primary_key=True)
    persona_id: Mapped[int] = mapped_column(
        "id_persona", ForeignKey("persona.id_persona"), unique=True
    )
    cuenta_id: Mapped[int] = mapped_column("id_cuenta", ForeignKey("cuenta.id_cuenta"), unique=True)
    fecha_registro: Mapped[datetime] = mapped_column(
        "fecha_creacion", FechaHoraUTC(), server_default=func.now()
    )
    persona: Mapped[Persona] = relationship(back_populates="solicitante")


class Administrador(Base):
    __tablename__ = "administrador"
    id: Mapped[int] = mapped_column("id_administrador", IDENTIFICADOR, Identity(), primary_key=True)
    cuenta_id: Mapped[int] = mapped_column("id_cuenta", ForeignKey("cuenta.id_cuenta"), unique=True)


class PerfilEstudiante(Base):
    __tablename__ = "solicitante_estudiante"
    solicitante_id: Mapped[int] = mapped_column(
        "id_solicitante", ForeignKey("solicitante.id_solicitante"), primary_key=True
    )
    persona_id: Mapped[int] = mapped_column(
        "id_persona", ForeignKey("persona.id_persona"), unique=True
    )
    codigo_universitario: Mapped[str] = mapped_column(
        "codigo_universitario", String(20), unique=True
    )
    programa: Mapped[str] = mapped_column("programa_academico", String(100))
    semestre: Mapped[int] = mapped_column("semestre", Integer)


class PerfilDocente(Base):
    __tablename__ = "solicitante_docente"
    solicitante_id: Mapped[int] = mapped_column(
        "id_solicitante", ForeignKey("solicitante.id_solicitante"), primary_key=True
    )
    persona_id: Mapped[int] = mapped_column(
        "id_persona", ForeignKey("persona.id_persona"), unique=True
    )
    codigo_institucional: Mapped[str] = mapped_column("codigo_docente", String(20), unique=True)
    especialidad: Mapped[str] = mapped_column("especialidad", String(120))
    departamento: Mapped[str] = mapped_column("departamento", String(100), default="EPCC")
    cargo: Mapped[str] = mapped_column("cargo", String(100), default="Docente")


class InformacionAcademica(Base):
    __tablename__ = "informacion_estudiante"
    id: Mapped[int] = mapped_column("id_informacion", IDENTIFICADOR, Identity(), primary_key=True)
    solicitante_id: Mapped[int] = mapped_column(
        "id_solicitante", ForeignKey("solicitante_estudiante.id_solicitante"), unique=True
    )
    persona_id: Mapped[int] = mapped_column(
        "id_persona", ForeignKey("persona.id_persona"), unique=True
    )
    promedio: Mapped[Decimal] = mapped_column("promedio_acumulado", Numeric(4, 2), default=0)
    creditos_aprobados: Mapped[int] = mapped_column("creditos_aprobados", Integer, default=0)
    creditos_reprobados: Mapped[int] = mapped_column("creditos_reprobados", Integer, default=0)
    creditos_cursando: Mapped[int] = mapped_column("creditos_cursando", Integer, default=0)
    situacion: Mapped[str] = mapped_column("situacion", String(30))
    periodo: Mapped[str] = mapped_column("periodo", String(30))
    fecha_verificacion: Mapped[datetime] = mapped_column(
        "fecha_verificacion", FechaHoraUTC(), server_default=func.now()
    )
    vigente_hasta: Mapped[datetime | None] = mapped_column("valido_hasta", FechaHoraUTC())
    __table_args__ = (
        CheckConstraint(
            "promedio_acumulado >= 0 AND creditos_aprobados >= 0 "
            "AND creditos_reprobados >= 0 AND creditos_cursando >= 0",
            name="ck_creditos_estudiante",
        ),
    )
