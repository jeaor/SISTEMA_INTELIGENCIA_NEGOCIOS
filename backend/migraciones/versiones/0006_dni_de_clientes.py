"""DNI de los clientes, para identificarlos al vender

Revisión: 0006
Revisión anterior: 0005
Fecha de creación: 2026-12-17
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0006"
down_revision: str | Sequence[str] | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Opcional: los clientes que ya existen no tienen DNI. Único, para que la
    # búsqueda por DNI en Ventas encuentre siempre a una sola persona.
    op.add_column("clientes", sa.Column("dni", sa.String(8), nullable=True, comment="DNI de 8 dígitos (opcional)."))
    op.create_unique_constraint("unico_clientes_dni", "clientes", ["dni"])
    op.create_check_constraint("verificacion_clientes_dni_valido", "clientes", "dni ~ '^[0-9]{8}$'")


def downgrade() -> None:
    op.drop_constraint("verificacion_clientes_dni_valido", "clientes", type_="check")
    op.drop_constraint("unico_clientes_dni", "clientes", type_="unique")
    op.drop_column("clientes", "dni")
