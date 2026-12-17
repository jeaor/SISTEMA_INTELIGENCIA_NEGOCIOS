import uuid

from sqlalchemy import CheckConstraint, String, Uuid, text
from sqlalchemy.orm import Mapped, mapped_column

from aplicacion.modelos.modelo_base import ModeloBase


class Categoria(ModeloBase):
    """Agrupación de productos."""

    __tablename__ = "categorias"
    __table_args__ = (
        CheckConstraint("btrim(nombre) <> ''", name="nombre_no_vacio"),
        {"comment": "Categorías de productos."},
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, server_default=text("uuidv7()"))
    nombre: Mapped[str] = mapped_column(String(100), unique=True)
