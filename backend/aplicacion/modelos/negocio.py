from decimal import Decimal

from sqlalchemy import CheckConstraint, Numeric, SmallInteger, String, text
from sqlalchemy.orm import Mapped, mapped_column

from aplicacion.modelos.modelo_base import ModeloBase


class Negocio(ModeloBase):
    """Datos del negocio para el ticket y la meta mensual. Siempre una sola fila."""

    __tablename__ = "negocio"
    __table_args__ = (
        CheckConstraint("id = 1", name="fila_unica"),
        CheckConstraint("btrim(nombre) <> ''", name="nombre_no_vacio"),
        CheckConstraint("meta_mensual > 0", name="meta_positiva"),
        CheckConstraint("descuento_vendedor BETWEEN 0 AND 100", name="descuento_vendedor_valido"),
        {"comment": "Datos del negocio (una sola fila)."},
    )

    id: Mapped[int] = mapped_column(SmallInteger, primary_key=True, server_default=text("1"), autoincrement=False)
    nombre: Mapped[str] = mapped_column(String(150))
    ruc: Mapped[str | None] = mapped_column(String(11))
    direccion: Mapped[str | None] = mapped_column(String(200))
    telefono: Mapped[str | None] = mapped_column(String(20))
    mensaje_ticket: Mapped[str | None] = mapped_column(String(200))
    meta_mensual: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    descuento_vendedor: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), server_default="10", comment="Porcentaje máximo que puede descontar un vendedor."
    )
