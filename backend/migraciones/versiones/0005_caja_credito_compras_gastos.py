"""Caja, crédito, descuentos, devoluciones, compras, gastos y datos del negocio

Revisión: 0005
Revisión anterior: 0004
Fecha de creación: 2026-12-16
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005"
down_revision: str | Sequence[str] | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _id() -> sa.Column:
    return sa.Column("id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False)


def _referencia(columna: str, tabla: str, ondelete: str = "RESTRICT") -> sa.ForeignKeyConstraint:
    return sa.ForeignKeyConstraint([columna], [f"{tabla}.id"], ondelete=ondelete)


def _fecha(columna: str = "fecha", valor=None) -> sa.Column:
    return sa.Column(columna, sa.DateTime(timezone=True), server_default=sa.func.now() if valor is None else valor, nullable=False)


def _cambiar_restriccion(tabla: str, nombre: str, condicion: str) -> None:
    op.drop_constraint(op.f(f"verificacion_{tabla}_{nombre}"), tabla, type_="check")
    op.create_check_constraint(nombre, tabla, condicion)


def upgrade() -> None:
    op.create_table(
        "negocio",
        sa.Column("id", sa.SmallInteger(), server_default=sa.text("1"), autoincrement=False, nullable=False),
        sa.Column("nombre", sa.String(150), nullable=False),
        sa.Column("ruc", sa.String(11)),
        sa.Column("direccion", sa.String(200)),
        sa.Column("telefono", sa.String(20)),
        sa.Column("mensaje_ticket", sa.String(200)),
        sa.Column("meta_mensual", sa.Numeric(12, 2)),
        sa.Column("descuento_vendedor", sa.Numeric(5, 2), server_default="10", nullable=False,
                  comment="Porcentaje máximo que puede descontar un vendedor."),
        sa.CheckConstraint("descuento_vendedor BETWEEN 0 AND 100", name="descuento_vendedor_valido"),
        sa.CheckConstraint("id = 1", name="fila_unica"),
        sa.CheckConstraint("btrim(nombre) <> ''", name="nombre_no_vacio"),
        sa.CheckConstraint("meta_mensual > 0", name="meta_positiva"),
        sa.PrimaryKeyConstraint("id"),
        comment="Datos del negocio (una sola fila).",
    )
    op.execute("INSERT INTO negocio (nombre, mensaje_ticket) VALUES ('Mi negocio', '¡Gracias por su compra!')")

    op.create_table(
        "cajas",
        _id(),
        sa.Column("usuario_id", sa.Uuid(), nullable=False),
        _fecha("abierta_en"),
        sa.Column("cerrada_en", sa.DateTime(timezone=True)),
        sa.Column("monto_inicial", sa.Numeric(10, 2), nullable=False),
        sa.Column("monto_esperado", sa.Numeric(12, 2)),
        sa.Column("monto_contado", sa.Numeric(12, 2)),
        sa.Column("nota", sa.String(200)),
        sa.CheckConstraint("monto_inicial >= 0", name="monto_inicial_no_negativo"),
        sa.CheckConstraint("monto_contado >= 0", name="monto_contado_no_negativo"),
        sa.CheckConstraint(
            "(cerrada_en IS NULL) = (monto_contado IS NULL) AND (cerrada_en IS NULL) = (monto_esperado IS NULL)",
            name="cierre_completo",
        ),
        _referencia("usuario_id", "usuarios"),
        sa.PrimaryKeyConstraint("id"),
        comment="Turnos de caja: apertura, cierre y diferencia.",
    )
    op.create_index(
        "indice_cajas_abierta", "cajas", ["usuario_id"], unique=True, postgresql_where=sa.text("cerrada_en IS NULL")
    )
    op.create_index("indice_cajas_abierta_en", "cajas", [sa.text("abierta_en DESC")])

    op.create_table(
        "movimientos_caja",
        _id(),
        sa.Column("caja_id", sa.Uuid(), nullable=False),
        _fecha(valor=sa.func.clock_timestamp()),
        sa.Column("monto", sa.Numeric(10, 2), nullable=False, comment="Positivo si entra, negativo si sale."),
        sa.Column("motivo", sa.String(200), nullable=False),
        sa.CheckConstraint("monto <> 0", name="monto_no_cero"),
        _referencia("caja_id", "cajas"),
        sa.PrimaryKeyConstraint("id"),
        comment="Ingresos y retiros de efectivo. Solo se inserta.",
    )

    op.create_table(
        "pagos_venta",
        _id(),
        sa.Column("venta_id", sa.Uuid(), nullable=False),
        sa.Column("usuario_id", sa.Uuid(), nullable=False),
        sa.Column("caja_id", sa.Uuid()),
        _fecha(valor=sa.func.clock_timestamp()),
        sa.Column("metodo_pago", sa.String(20), nullable=False),
        sa.Column("monto", sa.Numeric(10, 2), nullable=False),
        sa.CheckConstraint(
            "metodo_pago IN ('efectivo', 'tarjeta', 'transferencia', 'yape_plin')", name="metodo_pago_valido"
        ),
        sa.CheckConstraint("monto <> 0", name="monto_no_cero"),
        _referencia("venta_id", "ventas"),
        _referencia("usuario_id", "usuarios"),
        _referencia("caja_id", "cajas"),
        sa.PrimaryKeyConstraint("id"),
        comment="Cobros y reembolsos de las ventas. Solo se inserta.",
    )
    # Las ventas completadas que ya existían se consideran cobradas.
    op.execute("""
        INSERT INTO pagos_venta (venta_id, usuario_id, fecha, metodo_pago, monto)
        SELECT id, usuario_id, fecha, metodo_pago, total FROM ventas WHERE estado = 'completado' AND total > 0
    """)

    op.add_column("detalle_ventas", sa.Column("descuento", sa.Numeric(10, 2), server_default="0", nullable=False))
    op.add_column("detalle_ventas", sa.Column("cantidad_devuelta", sa.Integer(), server_default="0", nullable=False))
    op.add_column("detalle_ventas", sa.Column("monto_devuelto", sa.Numeric(10, 2), server_default="0", nullable=False))
    op.create_check_constraint("descuento_valido", "detalle_ventas", "descuento BETWEEN 0 AND subtotal")
    op.create_check_constraint(
        "cantidad_devuelta_valida", "detalle_ventas", "cantidad_devuelta BETWEEN 0 AND cantidad"
    )
    op.create_check_constraint(
        "monto_devuelto_valido", "detalle_ventas", "monto_devuelto BETWEEN 0 AND subtotal - descuento"
    )
    op.alter_column(
        "ventas", "total", comment="Lo vendido menos descuentos y devoluciones; lo calcula la API.",
        existing_comment="Suma de detalle_ventas.subtotal; la calcula la API.",
    )
    _cambiar_restriccion(
        "ventas", "metodo_pago_valido",
        "metodo_pago IN ('efectivo', 'tarjeta', 'transferencia', 'yape_plin', 'credito')",
    )
    _cambiar_restriccion(
        "movimientos_stock", "tipo_valido",
        "tipo IN ('inicial', 'venta', 'anulacion', 'devolucion', 'compra', 'entrada', 'salida', 'conteo')",
    )

    op.create_table(
        "proveedores",
        _id(),
        sa.Column("nombre", sa.String(150), nullable=False),
        sa.Column("ruc", sa.String(11)),
        sa.Column("telefono", sa.String(20)),
        sa.CheckConstraint("btrim(nombre) <> ''", name="nombre_no_vacio"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("nombre"),
        sa.UniqueConstraint("ruc"),
        comment="A quién le compra el negocio.",
    )
    op.create_table(
        "compras",
        _id(),
        sa.Column("proveedor_id", sa.Uuid(), nullable=False),
        sa.Column("usuario_id", sa.Uuid(), nullable=False),
        _fecha(),
        sa.Column("comprobante", sa.String(50)),
        sa.Column("total", sa.Numeric(10, 2), nullable=False),
        sa.CheckConstraint("total >= 0", name="total_no_negativo"),
        _referencia("proveedor_id", "proveedores"),
        _referencia("usuario_id", "usuarios"),
        sa.PrimaryKeyConstraint("id"),
        comment="Compras de mercadería a proveedores.",
    )
    op.create_index("indice_compras_fecha", "compras", [sa.text("fecha DESC")])
    op.create_table(
        "detalle_compras",
        _id(),
        sa.Column("compra_id", sa.Uuid(), nullable=False),
        sa.Column("producto_id", sa.Uuid(), nullable=False),
        sa.Column("cantidad", sa.Integer(), nullable=False),
        sa.Column("costo_unitario", sa.Numeric(10, 2), nullable=False),
        sa.CheckConstraint("cantidad > 0", name="cantidad_positiva"),
        sa.CheckConstraint("costo_unitario >= 0", name="costo_unitario_no_negativo"),
        _referencia("compra_id", "compras", "CASCADE"),
        _referencia("producto_id", "productos"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("compra_id", "producto_id"),
        comment="Productos incluidos en cada compra.",
    )
    op.create_table(
        "gastos",
        _id(),
        sa.Column("fecha", sa.Date(), nullable=False),
        sa.Column("categoria", sa.String(50), nullable=False),
        sa.Column("descripcion", sa.String(200)),
        sa.Column("monto", sa.Numeric(10, 2), nullable=False),
        sa.Column("usuario_id", sa.Uuid(), nullable=False),
        sa.Column("movimiento_caja_id", sa.Uuid()),
        _fecha("created_at"),
        sa.CheckConstraint("monto > 0", name="monto_positivo"),
        _referencia("usuario_id", "usuarios"),
        _referencia("movimiento_caja_id", "movimientos_caja"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("movimiento_caja_id"),
        comment="Gastos del negocio; se restan de la ganancia bruta.",
    )
    op.create_index("indice_gastos_fecha", "gastos", [sa.text("fecha DESC")])

    for tabla, columna in (
        ("cajas", "usuario_id"), ("movimientos_caja", "caja_id"), ("pagos_venta", "venta_id"),
        ("pagos_venta", "usuario_id"), ("pagos_venta", "caja_id"), ("compras", "proveedor_id"),
        ("compras", "usuario_id"), ("detalle_compras", "producto_id"), ("gastos", "usuario_id"),
    ):
        op.create_index(f"indice_{tabla}_{columna}", tabla, [columna])

    # Los registros de dinero son de solo inserción para la API.
    op.execute("""
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'bi_aplicacion') THEN
                GRANT SELECT, INSERT, UPDATE, DELETE ON negocio, cajas, proveedores, compras, detalle_compras, gastos
                    TO bi_aplicacion;
                REVOKE DELETE ON cajas, negocio FROM bi_aplicacion;
                REVOKE ALL ON pagos_venta, movimientos_caja FROM bi_aplicacion;
                GRANT SELECT, INSERT ON pagos_venta, movimientos_caja TO bi_aplicacion;
            END IF;
        END $$
    """)


def downgrade() -> None:
    for tabla in ("gastos", "detalle_compras", "compras", "proveedores", "pagos_venta", "movimientos_caja", "cajas", "negocio"):
        op.drop_table(tabla)
    _cambiar_restriccion(
        "movimientos_stock", "tipo_valido",
        "tipo IN ('inicial', 'venta', 'anulacion', 'entrada', 'salida', 'conteo')",
    )
    _cambiar_restriccion(
        "ventas", "metodo_pago_valido", "metodo_pago IN ('efectivo', 'tarjeta', 'transferencia', 'yape_plin')"
    )
    op.alter_column("ventas", "total", comment="Suma de detalle_ventas.subtotal; la calcula la API.")
    for columna in ("monto_devuelto", "cantidad_devuelta", "descuento"):
        op.drop_column("detalle_ventas", columna)
