import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, LargeBinary, String, func
from sqlalchemy.orm import Mapped, mapped_column

from aplicacion.modelos.modelo_base import ModeloBase


class QrPago(ModeloBase):
    """Código QR con el que se cobra un método de pago (hoy, Yape/Plin).

    Solo el administrador lo puede cambiar: así un vendedor no puede sustituirlo
    por su propio QR y desviar los cobros.
    """

    __tablename__ = "qr_pagos"
    __table_args__ = (
        CheckConstraint("metodo_pago IN ('yape_plin')", name="metodo_pago_valido"),
        CheckConstraint(
            "tipo_contenido IN ('image/png', 'image/jpeg', 'image/webp')", name="tipo_contenido_valido"
        ),
        # 2 MB como máximo, igual que valida la API.
        CheckConstraint("octet_length(imagen) <= 2097152", name="imagen_maximo_2mb"),
        {"comment": "Códigos QR de cobro configurados por el administrador."},
    )

    metodo_pago: Mapped[str] = mapped_column(String(50), primary_key=True)
    imagen: Mapped[bytes] = mapped_column(LargeBinary)
    tipo_contenido: Mapped[str] = mapped_column(String(20))
    titular: Mapped[str | None] = mapped_column(
        String(100), comment="Nombre que debe aparecer al pagar; permite verificar el destino."
    )
    actualizado_en: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
    # SET NULL: si se elimina al usuario que lo subió, el QR se conserva.
    actualizado_por: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("usuarios.id", ondelete="SET NULL")
    )
