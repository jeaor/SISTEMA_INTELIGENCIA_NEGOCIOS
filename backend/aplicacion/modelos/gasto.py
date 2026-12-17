import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, Date, DateTime, ForeignKey, Index, Numeric, String, Uuid, func, text
from sqlalchemy.orm import Mapped, mapped_column

from aplicacion.modelos.modelo_base import ModeloBase


class Gasto(ModeloBase):
    """Gasto del negocio que no es mercadería: alquiler, luz, sueldos..."""

    __tablename__ = "gastos"
    __table_args__ = (
        CheckConstraint("monto > 0", name="monto_positivo"),
        Index("indice_gastos_fecha", text("fecha DESC")),
        {"comment": "Gastos del negocio; se restan de la ganancia bruta."},
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, server_default=text("uuidv7()"))
    fecha: Mapped[date] = mapped_column(Date)
    categoria: Mapped[str] = mapped_column(String(50))
    descripcion: Mapped[str | None] = mapped_column(String(200))
    monto: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    usuario_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("usuarios.id", ondelete="RESTRICT"), index=True)
    # Solo si se pagó con efectivo de la caja abierta.
    movimiento_caja_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("movimientos_caja.id", ondelete="RESTRICT"), unique=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
