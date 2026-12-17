import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, String, Uuid, func, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from aplicacion.modelos.modelo_base import ModeloBase
from aplicacion.modelos.usuario import Usuario


class MovimientoStock(ModeloBase):
    """Cada entrada o salida de inventario: cuánto, por qué y quién.

    Es un registro de solo inserción: el rol de la API no tiene permiso para
    modificarlo ni borrarlo, así nadie puede ocultar un faltante.
    """

    __tablename__ = "movimientos_stock"
    __table_args__ = (
        CheckConstraint(
            "tipo IN ('inicial', 'venta', 'anulacion', 'devolucion', 'compra', 'entrada', 'salida', 'conteo')",
            name="tipo_valido",
        ),
        CheckConstraint("cantidad <> 0", name="cantidad_no_cero"),
        CheckConstraint("stock_resultante >= 0", name="stock_resultante_no_negativo"),
        Index("indice_movimientos_stock_producto_id_fecha", "producto_id", text("fecha DESC")),
        {"comment": "Historial de cambios de stock. Solo se inserta."},
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, server_default=text("uuidv7()"))
    producto_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("productos.id", ondelete="CASCADE"))
    # NULL solo en los movimientos creados por la migración.
    usuario_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("usuarios.id", ondelete="RESTRICT"), index=True
    )
    venta_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("ventas.id", ondelete="RESTRICT"), index=True)
    # clock_timestamp(): hora real de la inserción, no la del inicio de la transacción.
    fecha: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.clock_timestamp())
    tipo: Mapped[str] = mapped_column(String(20))
    cantidad: Mapped[int] = mapped_column(Integer, comment="Positiva si entra stock, negativa si sale.")
    stock_resultante: Mapped[int] = mapped_column(Integer)
    motivo: Mapped[str | None] = mapped_column(String(200))

    usuario: Mapped[Usuario | None] = relationship(lazy="joined")
