import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, String, Uuid, func, text
from sqlalchemy.orm import Mapped, mapped_column

from aplicacion.modelos.modelo_base import ModeloBase


class Cliente(ModeloBase):
    """Comprador del negocio. El email es opcional pero único."""

    __tablename__ = "clientes"
    __table_args__ = (
        CheckConstraint("email = lower(email)", name="email_minusculas"),
        CheckConstraint("btrim(nombre) <> ''", name="nombre_no_vacio"),
        {"comment": "Cartera de clientes del negocio."},
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, server_default=text("uuidv7()"))
    nombre: Mapped[str] = mapped_column(String(150))
    email: Mapped[str | None] = mapped_column(String(150), unique=True)
    telefono: Mapped[str | None] = mapped_column(String(20))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
