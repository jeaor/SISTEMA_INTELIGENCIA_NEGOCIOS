"""La API puede leer alembic_version, necesario para la copia de seguridad

pg_dump copia todas las tablas con el rol de la API. La versión de las
migraciones debe ir en la copia para que al restaurarla Alembic sepa dónde quedó.

Revisión: 0004
Revisión anterior: 0003
Fecha de creación: 2026-12-16
"""
from collections.abc import Sequence

from alembic import op

revision: str = "0004"
down_revision: str | Sequence[str] | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _si_existe_el_rol(sentencias: str) -> None:
    op.execute(f"""
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'bi_aplicacion') THEN
                {sentencias}
            END IF;
        END $$
    """)


def upgrade() -> None:
    _si_existe_el_rol(
        "REVOKE ALL ON alembic_version FROM bi_aplicacion; GRANT SELECT ON alembic_version TO bi_aplicacion;"
    )


def downgrade() -> None:
    _si_existe_el_rol("REVOKE ALL ON alembic_version FROM bi_aplicacion;")
