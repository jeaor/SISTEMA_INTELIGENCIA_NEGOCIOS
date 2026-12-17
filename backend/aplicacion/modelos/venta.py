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
from aplicacion.modelos.usuario import Usuario



class Venta(ModeloBase):
    """Cabecera de una venta. Las ventas se anulan, nunca se borran."""

    __tablename__ = "ventas"
    __table_args__ = (
        CheckConstraint(
            "metodo_pago IN ('efectivo', 'tarjeta', 'transferencia', 'yape_plin', 'credito')",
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
        Numeric(10, 2), comment="Lo vendido menos descuentos y devoluciones; lo calcula la API."
    )
    estado: Mapped[str] = mapped_column(String(20), server_default="completado")

    cliente: Mapped[Cliente | None] = relationship(lazy="joined")
    usuario: Mapped[Usuario] = relationship(lazy="joined")
    pagos: Mapped[list["PagoVenta"]] = relationship(order_by="PagoVenta.fecha", viewonly=True)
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
        CheckConstraint("descuento BETWEEN 0 AND subtotal", name="descuento_valido"),
        CheckConstraint("cantidad_devuelta BETWEEN 0 AND cantidad", name="cantidad_devuelta_valida"),
        CheckConstraint("monto_devuelto BETWEEN 0 AND subtotal - descuento", name="monto_devuelto_valido"),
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
    # Parte del descuento de la venta que corresponde a esta línea.
    descuento: Mapped[Decimal] = mapped_column(Numeric(10, 2), server_default="0")
    cantidad_devuelta: Mapped[int] = mapped_column(Integer, server_default="0")
    monto_devuelto: Mapped[Decimal] = mapped_column(Numeric(10, 2), server_default="0")

    venta: Mapped[Venta] = relationship(back_populates="detalles")
    producto: Mapped[Producto] = relationship(lazy="joined")


class PagoVenta(ModeloBase):
    """Dinero recibido por una venta, o devuelto si el monto es negativo.

    Una venta al contado tiene un pago por el total; una al crédito, los abonos
    que haga el cliente. El saldo es el total menos la suma de los pagos.
    """

    __tablename__ = "pagos_venta"
    __table_args__ = (
        CheckConstraint(
            "metodo_pago IN ('efectivo', 'tarjeta', 'transferencia', 'yape_plin')", name="metodo_pago_valido"
        ),
        CheckConstraint("monto <> 0", name="monto_no_cero"),
        {"comment": "Cobros y reembolsos de las ventas. Solo se inserta."},
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, server_default=text("uuidv7()"))
    venta_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("ventas.id", ondelete="RESTRICT"), index=True)
    usuario_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("usuarios.id", ondelete="RESTRICT"), index=True)
    # Solo el efectivo cobrado con una caja abierta.
    caja_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("cajas.id", ondelete="RESTRICT"), index=True)
    fecha: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.clock_timestamp())
    metodo_pago: Mapped[str] = mapped_column(String(20))
    monto: Mapped[Decimal] = mapped_column(Numeric(10, 2))
