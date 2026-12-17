import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Numeric, String, Uuid, func, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from aplicacion.modelos.modelo_base import ModeloBase
from aplicacion.modelos.usuario import Usuario


class Caja(ModeloBase):
    """Turno de caja de una persona, desde que la abre hasta que cuenta el dinero."""

    __tablename__ = "cajas"
    __table_args__ = (
        CheckConstraint("monto_inicial >= 0", name="monto_inicial_no_negativo"),
        CheckConstraint("monto_contado >= 0", name="monto_contado_no_negativo"),
        CheckConstraint(
            "(cerrada_en IS NULL) = (monto_contado IS NULL) AND (cerrada_en IS NULL) = (monto_esperado IS NULL)",
            name="cierre_completo",
        ),
        # Cada persona puede tener como máximo una caja abierta.
        Index("indice_cajas_abierta", "usuario_id", unique=True, postgresql_where=text("cerrada_en IS NULL")),
        Index("indice_cajas_abierta_en", text("abierta_en DESC")),
        {"comment": "Turnos de caja: apertura, cierre y diferencia."},
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, server_default=text("uuidv7()"))
    usuario_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("usuarios.id", ondelete="RESTRICT"), index=True)
    abierta_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    cerrada_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    monto_inicial: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    monto_esperado: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    monto_contado: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    nota: Mapped[str | None] = mapped_column(String(200))

    usuario: Mapped[Usuario] = relationship(lazy="joined")


class MovimientoCaja(ModeloBase):
    """Efectivo que entra o sale de la caja sin ser una venta."""

    __tablename__ = "movimientos_caja"
    __table_args__ = (
        CheckConstraint("monto <> 0", name="monto_no_cero"),
        {"comment": "Ingresos y retiros de efectivo. Solo se inserta."},
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, server_default=text("uuidv7()"))
    caja_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("cajas.id", ondelete="RESTRICT"), index=True)
    fecha: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.clock_timestamp())
    monto: Mapped[Decimal] = mapped_column(Numeric(10, 2), comment="Positivo si entra, negativo si sale.")
    motivo: Mapped[str] = mapped_column(String(200))
