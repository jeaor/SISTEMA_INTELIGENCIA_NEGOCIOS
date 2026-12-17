import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
    Uuid,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from aplicacion.modelos.modelo_base import ModeloBase
from aplicacion.modelos.producto import Producto


class Proveedor(ModeloBase):
    __tablename__ = "proveedores"
    __table_args__ = (
        CheckConstraint("btrim(nombre) <> ''", name="nombre_no_vacio"),
        {"comment": "A quién le compra el negocio."},
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, server_default=text("uuidv7()"))
    nombre: Mapped[str] = mapped_column(String(150), unique=True)
    ruc: Mapped[str | None] = mapped_column(String(11), unique=True)
    telefono: Mapped[str | None] = mapped_column(String(20))


class Compra(ModeloBase):
    """Mercadería recibida: aumenta el stock y actualiza el costo."""

    __tablename__ = "compras"
    __table_args__ = (
        CheckConstraint("total >= 0", name="total_no_negativo"),
        Index("indice_compras_fecha", text("fecha DESC")),
        {"comment": "Compras de mercadería a proveedores."},
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, server_default=text("uuidv7()"))
    proveedor_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("proveedores.id", ondelete="RESTRICT"), index=True)
    usuario_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("usuarios.id", ondelete="RESTRICT"), index=True)
    fecha: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    comprobante: Mapped[str | None] = mapped_column(String(50))
    total: Mapped[Decimal] = mapped_column(Numeric(10, 2))

    proveedor: Mapped[Proveedor] = relationship(lazy="joined")
    detalles: Mapped[list["DetalleCompra"]] = relationship(cascade="all, delete-orphan", passive_deletes=True)


class DetalleCompra(ModeloBase):
    __tablename__ = "detalle_compras"
    __table_args__ = (
        UniqueConstraint("compra_id", "producto_id"),
        CheckConstraint("cantidad > 0", name="cantidad_positiva"),
        CheckConstraint("costo_unitario >= 0", name="costo_unitario_no_negativo"),
        {"comment": "Productos incluidos en cada compra."},
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, server_default=text("uuidv7()"))
    compra_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("compras.id", ondelete="CASCADE"))
    producto_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("productos.id", ondelete="RESTRICT"), index=True)
    cantidad: Mapped[int] = mapped_column(Integer)
    costo_unitario: Mapped[Decimal] = mapped_column(Numeric(10, 2))

    producto: Mapped[Producto] = relationship(lazy="joined")
