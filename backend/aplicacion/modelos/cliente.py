import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, String, Uuid, func, text
from sqlalchemy.orm import Mapped, mapped_column

from aplicacion.modelos.modelo_base import ModeloBase


class Cliente(ModeloBase):
    """Comprador del negocio. Se registra al venderle; DNI y email son opcionales pero únicos."""

    __tablename__ = "clientes"
    __table_args__ = (
        CheckConstraint("email = lower(email)", name="email_minusculas"),
        CheckConstraint("btrim(nombre) <> ''", name="nombre_no_vacio"),
        CheckConstraint("dni ~ '^[0-9]{8}$'", name="dni_valido"),
        {"comment": "Cartera de clientes del negocio."},
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, server_default=text("uuidv7()"))
    nombre: Mapped[str] = mapped_column(String(150))
    dni: Mapped[str | None] = mapped_column(String(8), unique=True, comment="DNI de 8 dígitos (opcional).")
    email: Mapped[str | None] = mapped_column(String(150), unique=True)
    telefono: Mapped[str | None] = mapped_column(String(20))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
