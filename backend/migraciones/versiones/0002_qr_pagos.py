"""Tabla qr_pagos para el código QR de Yape/Plin

Revisión: 0002
Revisión anterior: 0001
Fecha de creación: 2026-12-10
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: str | Sequence[str] | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "qr_pagos",
        sa.Column("metodo_pago", sa.String(50), nullable=False),
        sa.Column("imagen", sa.LargeBinary(), nullable=False),
        sa.Column("tipo_contenido", sa.String(20), nullable=False),
        sa.Column(
            "titular", sa.String(100), nullable=True,
            comment="Nombre que debe aparecer al pagar; permite verificar el destino.",
        ),
        sa.Column(
            "actualizado_en", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("actualizado_por", sa.Uuid(), nullable=True),
        sa.CheckConstraint("metodo_pago IN ('yape_plin')", name="metodo_pago_valido"),
        sa.CheckConstraint(
            "tipo_contenido IN ('image/png', 'image/jpeg', 'image/webp')", name="tipo_contenido_valido"
        ),
        sa.CheckConstraint("octet_length(imagen) <= 2097152", name="imagen_maximo_2mb"),
        sa.ForeignKeyConstraint(["actualizado_por"], ["usuarios.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("metodo_pago"),
        comment="Códigos QR de cobro configurados por el administrador.",
    )


def downgrade() -> None:
    op.drop_table("qr_pagos")
