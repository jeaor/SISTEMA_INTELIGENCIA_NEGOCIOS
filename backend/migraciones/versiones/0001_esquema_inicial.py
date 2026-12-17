"""Esquema inicial creado por base_datos/esquema_inicial.sql

Las tablas usuarios, clientes, categorias, productos, ventas y detalle_ventas
se crean con ese script (incluye los datos de prueba). Esta revisión no hace
nada: solo marca ese punto de partida para las migraciones siguientes.

Revisión: 0001
Revisión anterior:
Fecha de creación: 2026-12-09
"""
from collections.abc import Sequence

revision: str = "0001"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
