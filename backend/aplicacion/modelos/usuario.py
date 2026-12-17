import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, String, Uuid, func, text
from sqlalchemy.orm import Mapped, mapped_column

from aplicacion.modelos.modelo_base import ModeloBase


class Usuario(ModeloBase):
    """Persona con acceso al sistema. Tabla creada por base_datos/esquema_inicial.sql."""

    __tablename__ = "usuarios"
    __table_args__ = (
        CheckConstraint("rol IN ('admin', 'vendedor')", name="rol_valido"),
        CheckConstraint("email = lower(email)", name="email_minusculas"),
        CheckConstraint("btrim(nombre) <> ''", name="nombre_no_vacio"),
        {"comment": "Usuarios con acceso al sistema."},
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, server_default=text("uuidv7()"))
    nombre: Mapped[str] = mapped_column(String(100))
    email: Mapped[str] = mapped_column(String(150), unique=True)
    password_hash: Mapped[str] = mapped_column(
        String(255), comment="Hash bcrypt; nunca la contraseña en texto plano."
    )
    rol: Mapped[str] = mapped_column(String(20), server_default="admin")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
