from __future__ import annotations

import json
from datetime import UTC, date, datetime
from decimal import Decimal
from enum import StrEnum
from typing import Any

from sqlalchemy import (
    JSON, BigInteger, Boolean, CheckConstraint, Date, DateTime, Enum, ForeignKey,
    Identity, Index, Integer, Numeric, String, Text, TypeDecorator,
    UniqueConstraint, case, func, select, text,
)
from sqlalchemy.ext.hybrid import hybrid_property
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql.elements import ColumnElement

from app.core.reglas import clasificar_reserva
from app.infrastructure.database import Base

from app.infrastructure.modelos_tipos import IDENTIFICADOR, UTCDateTime, Role, PersonState, UnitState, ReservationState, LoanState, UseMode, TimeUnit, enum_type

class Person(Base):
    __tablename__ = "persona"
    __table_args__ = (
        CheckConstraint("fecha_fin IS NULL OR fecha_fin > fecha_inicio", name="ck_fechas_persona"),
    )
    id: Mapped[int] = mapped_column("id_persona", IDENTIFICADOR, Identity(), primary_key=True)
    first_names: Mapped[str] = mapped_column("nombres", String(100))
    last_names: Mapped[str] = mapped_column("apellidos", String(100), default="")
    cui: Mapped[str | None] = mapped_column(String(20), unique=True)
    document_type: Mapped[str] = mapped_column("tipo_documento", String(20))
    document_number: Mapped[str] = mapped_column("documento_identidad", String(20), unique=True)
    institutional_email: Mapped[str] = mapped_column("correo", String(150), unique=True)
    phone: Mapped[str | None] = mapped_column("telefono", String(20))
    active: Mapped[bool] = mapped_column("activo", Boolean, default=True)
    role: Mapped[Role] = mapped_column("rol", enum_type(Role, "rol_persona"))
    school_affiliation: Mapped[str] = mapped_column("afiliacion", String(100))
    start_date: Mapped[date] = mapped_column("fecha_inicio", Date)
    end_date: Mapped[date | None] = mapped_column("fecha_fin", Date)
    created_at: Mapped[datetime] = mapped_column(
        "fecha_creacion", UTCDateTime(), server_default=func.now()
    )
    account: Mapped[Account | None] = relationship(back_populates="person", uselist=False)
    applicant: Mapped[Solicitante | None] = relationship(back_populates="person", uselist=False)
    student_profile: Mapped[StudentProfile | None] = relationship(uselist=False)
    teacher_profile: Mapped[TeacherProfile | None] = relationship(uselist=False)
    academic_record: Mapped[AcademicRecord | None] = relationship(uselist=False)

    @hybrid_property
    def full_name(self) -> str:
        return f"{self.first_names} {self.last_names}".strip()

    @full_name.inplace.setter
    def _nombre_completo(self, value: str) -> None:
        # Compatibilidad: no inventar apellidos al recibir un nombre sin desglosar.
        self.first_names, self.last_names = value, ""

    @full_name.inplace.expression
    @classmethod
    def _expresion_nombre(cls) -> ColumnElement[str]:
        return func.trim(cls.first_names + " " + cls.last_names)

    @hybrid_property
    def state(self) -> PersonState:
        return PersonState.ACTIVE if self.active else PersonState.INACTIVE

    @state.inplace.setter
    def _estado(self, value: PersonState) -> None:
        self.active = value == PersonState.ACTIVE

    @state.inplace.expression
    @classmethod
    def _expresion_estado(cls) -> ColumnElement[str]:
        return case(
            (cls.active.is_(True), PersonState.ACTIVE.value), else_=PersonState.INACTIVE.value
        )

    @property
    def is_admin(self) -> bool:
        return self.account is not None and self.account.administrator is not None

    @property
    def applicant_id(self) -> int | None:
        return self.applicant.id if self.applicant else None

class Account(Base):
    __tablename__ = "cuenta"
    id: Mapped[int] = mapped_column("id_cuenta", IDENTIFICADOR, Identity(), primary_key=True)
    person_id: Mapped[int] = mapped_column(
        "id_persona", ForeignKey("persona.id_persona"), unique=True
    )
    username: Mapped[str] = mapped_column("nombre_usuario", String(50), unique=True)
    password_hash: Mapped[str] = mapped_column("contrasena_hash", String(255))
    status: Mapped[str] = mapped_column("estado", String(20), default="activa")
    session_version: Mapped[int] = mapped_column("version_sesion", Integer, default=0)
    last_login_at: Mapped[datetime | None] = mapped_column("ultimo_acceso", UTCDateTime())
    created_at: Mapped[datetime] = mapped_column(
        "fecha_creacion", UTCDateTime(), server_default=func.now()
    )
    person: Mapped[Person] = relationship(back_populates="account")
    administrator: Mapped[Administrador | None] = relationship(uselist=False)

    @property
    def active(self) -> bool:
        return self.status == "activa"

    @active.setter
    def active(self, valor: bool) -> None:
        self.status = "activa" if valor else "inactiva"

class Solicitante(Base):
    """Identidad del solicitante; las credenciales pertenecen solamente a cuenta."""

    __tablename__ = "solicitante"
    id: Mapped[int] = mapped_column("id_solicitante", IDENTIFICADOR, Identity(), primary_key=True)
    person_id: Mapped[int] = mapped_column(
        "id_persona", ForeignKey("persona.id_persona"), unique=True
    )
    account_id: Mapped[int] = mapped_column(
        "id_cuenta", ForeignKey("cuenta.id_cuenta"), unique=True
    )
    created_at: Mapped[datetime] = mapped_column(
        "fecha_creacion", UTCDateTime(), server_default=func.now()
    )
    person: Mapped[Person] = relationship(back_populates="applicant")

class Administrador(Base):
    __tablename__ = "administrador"
    id: Mapped[int] = mapped_column("id_administrador", IDENTIFICADOR, Identity(), primary_key=True)
    account_id: Mapped[int] = mapped_column(
        "id_cuenta", ForeignKey("cuenta.id_cuenta"), unique=True
    )

class StudentProfile(Base):
    __tablename__ = "solicitante_estudiante"
    applicant_id: Mapped[int] = mapped_column(
        "id_solicitante", ForeignKey("solicitante.id_solicitante"), primary_key=True
    )
    person_id: Mapped[int] = mapped_column(
        "id_persona", ForeignKey("persona.id_persona"), unique=True
    )
    university_code: Mapped[str] = mapped_column("codigo_universitario", String(20), unique=True)
    program: Mapped[str] = mapped_column("programa_academico", String(100))
    semester: Mapped[int] = mapped_column("semestre", Integer)

class TeacherProfile(Base):
    __tablename__ = "solicitante_docente"
    applicant_id: Mapped[int] = mapped_column(
        "id_solicitante", ForeignKey("solicitante.id_solicitante"), primary_key=True
    )
    person_id: Mapped[int] = mapped_column(
        "id_persona", ForeignKey("persona.id_persona"), unique=True
    )
    institutional_code: Mapped[str] = mapped_column("codigo_docente", String(20), unique=True)
    specialty: Mapped[str] = mapped_column("especialidad", String(120))
    department: Mapped[str] = mapped_column("departamento", String(100), default="EPCC")
    position: Mapped[str] = mapped_column("cargo", String(100), default="Docente")

class AcademicRecord(Base):
    __tablename__ = "informacion_estudiante"
    id: Mapped[int] = mapped_column("id_informacion", IDENTIFICADOR, Identity(), primary_key=True)
    applicant_id: Mapped[int] = mapped_column(
        "id_solicitante", ForeignKey("solicitante_estudiante.id_solicitante"), unique=True
    )
    person_id: Mapped[int] = mapped_column(
        "id_persona", ForeignKey("persona.id_persona"), unique=True
    )
    average: Mapped[Decimal] = mapped_column("promedio_acumulado", Numeric(4, 2), default=0)
    passed_credits: Mapped[int] = mapped_column("creditos_aprobados", Integer, default=0)
    failed_credits: Mapped[int] = mapped_column("creditos_reprobados", Integer, default=0)
    current_credits: Mapped[int] = mapped_column("creditos_cursando", Integer, default=0)
    status: Mapped[str] = mapped_column("situacion", String(30))
    term: Mapped[str] = mapped_column("periodo", String(30))
    checked_at: Mapped[datetime] = mapped_column(
        "fecha_verificacion", UTCDateTime(), server_default=func.now()
    )
    valid_until: Mapped[datetime | None] = mapped_column("valido_hasta", UTCDateTime())
    __table_args__ = (
        CheckConstraint(
            "promedio_acumulado >= 0 AND creditos_aprobados >= 0 "
            "AND creditos_reprobados >= 0 AND creditos_cursando >= 0",
            name="ck_creditos_estudiante",
        ),
    )
