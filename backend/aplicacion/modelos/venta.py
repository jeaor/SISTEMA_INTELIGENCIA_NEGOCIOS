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

from aplicacion.modelos.cliente import Cliente
from aplicacion.modelos.modelo_base import ModeloBase
from aplicacion.modelos.producto import Producto

METODOS_PAGO = ("efectivo", "tarjeta", "transferencia", "yape_plin")
ESTADOS_VENTA = ("completado", "pendiente", "anulado")


class Venta(ModeloBase):
    """Cabecera de una venta. Las ventas se anulan, nunca se borran."""

    __tablename__ = "ventas"
    __table_args__ = (
        CheckConstraint(
            "metodo_pago IN ('efectivo', 'tarjeta', 'transferencia', 'yape_plin')",
            name="metodo_pago_valido",
        ),
        CheckConstraint("total >= 0", name="total_no_negativo"),
        CheckConstraint("estado IN ('completado', 'pendiente', 'anulado')", name="estado_valido"),
        Index("indice_ventas_fecha", text("fecha DESC")),
        {"comment": "Cabecera de las ventas."},
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, server_default=text("uuidv7()"))
    cliente_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("clientes.id", ondelete="RESTRICT"),
        index=True,
        comment="NULL cuando la venta es a público general.",
    )
    usuario_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("usuarios.id", ondelete="RESTRICT"), index=True
    )
    fecha: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    metodo_pago: Mapped[str] = mapped_column(String(50))
    total: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), comment="Suma de detalle_ventas.subtotal; la calcula la API."
    )
    estado: Mapped[str] = mapped_column(String(20), server_default="completado")

    cliente: Mapped[Cliente | None] = relationship(lazy="joined")
    detalles: Mapped[list["DetalleVenta"]] = relationship(
        back_populates="venta", cascade="all, delete-orphan", passive_deletes=True
    )


class DetalleVenta(ModeloBase):
    """Línea de una venta con el precio vigente al momento de vender."""

    __tablename__ = "detalle_ventas"
    __table_args__ = (
        UniqueConstraint("venta_id", "producto_id"),
        CheckConstraint("cantidad > 0", name="cantidad_positiva"),
        CheckConstraint("precio_unitario >= 0", name="precio_unitario_no_negativo"),
        CheckConstraint("costo_unitario >= 0", name="costo_unitario_no_negativo"),
        CheckConstraint("subtotal = cantidad * precio_unitario", name="subtotal_correcto"),
        {"comment": "Productos incluidos en cada venta."},
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, server_default=text("uuidv7()"))
    venta_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("ventas.id", ondelete="CASCADE"))
    producto_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("productos.id", ondelete="RESTRICT"), index=True
    )
    cantidad: Mapped[int] = mapped_column(Integer)
    precio_unitario: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    subtotal: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    costo_unitario: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 2), comment="Costo vigente al vender. NULL = no estaba registrado."
    )

    venta: Mapped[Venta] = relationship(back_populates="detalles")
    producto: Mapped[Producto] = relationship(lazy="joined")
