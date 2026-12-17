"""Costo de los productos y registro de movimientos de stock

Revisión: 0003
Revisión anterior: 0002
Fecha de creación: 2026-12-16
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003"
down_revision: str | Sequence[str] | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # NULL = costo desconocido. No se usa 0 porque inflaría la ganancia.
    op.add_column("productos", sa.Column(
        "costo", sa.Numeric(10, 2), nullable=True,
        comment="Lo que cuesta al negocio cada unidad. NULL = sin registrar.",
    ))
    op.create_check_constraint("costo_no_negativo", "productos", "costo >= 0")
    op.add_column("detalle_ventas", sa.Column(
        "costo_unitario", sa.Numeric(10, 2), nullable=True,
        comment="Costo vigente al vender. NULL = no estaba registrado.",
    ))
    op.create_check_constraint("costo_unitario_no_negativo", "detalle_ventas", "costo_unitario >= 0")

    op.create_table(
        "movimientos_stock",
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.Column("producto_id", sa.Uuid(), nullable=False),
        sa.Column("usuario_id", sa.Uuid(), nullable=True),
        sa.Column("venta_id", sa.Uuid(), nullable=True),
        sa.Column("fecha", sa.DateTime(timezone=True), server_default=sa.func.clock_timestamp(), nullable=False),
        sa.Column("tipo", sa.String(20), nullable=False),
        sa.Column("cantidad", sa.Integer(), nullable=False, comment="Positiva si entra stock, negativa si sale."),
        sa.Column("stock_resultante", sa.Integer(), nullable=False),
        sa.Column("motivo", sa.String(200), nullable=True),
        sa.CheckConstraint(
            "tipo IN ('inicial', 'venta', 'anulacion', 'entrada', 'salida', 'conteo')", name="tipo_valido"
        ),
        sa.CheckConstraint("cantidad <> 0", name="cantidad_no_cero"),
        sa.CheckConstraint("stock_resultante >= 0", name="stock_resultante_no_negativo"),
        sa.ForeignKeyConstraint(["producto_id"], ["productos.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["usuario_id"], ["usuarios.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["venta_id"], ["ventas.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        comment="Historial de cambios de stock. Solo se inserta.",
    )
    op.create_index(
        "indice_movimientos_stock_producto_id_fecha", "movimientos_stock", ["producto_id", sa.text("fecha DESC")]
    )
    op.create_index("indice_movimientos_stock_usuario_id", "movimientos_stock", ["usuario_id"])
    op.create_index("indice_movimientos_stock_venta_id", "movimientos_stock", ["venta_id"])

    # Punto de partida del historial para los productos que ya existían.
    op.execute("""
        INSERT INTO movimientos_stock (producto_id, tipo, cantidad, stock_resultante, motivo)
        SELECT id, 'inicial', stock, stock, 'Stock al activar el historial' FROM productos WHERE stock > 0
    """)

    # La API puede leer y agregar movimientos, pero no alterarlos.
    op.execute("""
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'bi_aplicacion') THEN
                REVOKE ALL ON movimientos_stock FROM bi_aplicacion;
                GRANT SELECT, INSERT ON movimientos_stock TO bi_aplicacion;
            END IF;
        END $$
    """)


def downgrade() -> None:
    op.drop_table("movimientos_stock")
    op.drop_column("detalle_ventas", "costo_unitario")
    op.drop_column("productos", "costo")
