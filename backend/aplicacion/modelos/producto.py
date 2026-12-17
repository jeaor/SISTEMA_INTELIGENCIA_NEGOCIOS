import uuid
from decimal import Decimal

from sqlalchemy import CheckConstraint, ForeignKey, Index, Integer, Numeric, String, Text, Uuid, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from aplicacion.modelos.categoria import Categoria
from aplicacion.modelos.modelo_base import ModeloBase


class Producto(ModeloBase):
    """Producto del inventario. La base de datos impide stock negativo."""

    __tablename__ = "productos"
    __table_args__ = (
        CheckConstraint("precio > 0", name="precio_positivo"),
        CheckConstraint("costo >= 0", name="costo_no_negativo"),
        CheckConstraint("stock >= 0", name="stock_no_negativo"),
        CheckConstraint("stock_minimo >= 0", name="stock_minimo_no_negativo"),
        CheckConstraint("btrim(nombre) <> ''", name="nombre_no_vacio"),
        Index("indice_productos_stock_bajo", "stock", postgresql_where=text("stock <= stock_minimo")),
        {"comment": "Catálogo de productos e inventario."},
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, server_default=text("uuidv7()"))
    sku: Mapped[str] = mapped_column(String(50), unique=True)
    nombre: Mapped[str] = mapped_column(String(150))
    descripcion: Mapped[str | None] = mapped_column(Text)
    precio: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    costo: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 2), comment="Lo que cuesta al negocio cada unidad. NULL = sin registrar."
    )
    stock: Mapped[int] = mapped_column(Integer, server_default="0")
    stock_minimo: Mapped[int] = mapped_column(
        Integer,
        server_default="5",
        comment="Por debajo o igual a este valor se genera alerta de stock bajo.",
    )
    categoria_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("categorias.id", ondelete="RESTRICT"), index=True
    )

    categoria: Mapped[Categoria | None] = relationship(lazy="joined")
