from pathlib import Path

from sqlalchemy import text

from aplicacion.configuracion.base_datos import motor_base_datos
from aplicacion.principal import aplicacion

DIRECTORIO_BACKEND = Path(__file__).resolve().parents[1]


def test_aplicacion_genera_documentacion():
    assert aplicacion.openapi()["info"]["title"] == "Sistema de Inteligencia de Negocios"


def test_motor_utiliza_postgresql_con_psycopg():
    assert motor_base_datos.url.drivername == "postgresql+psycopg"


def test_las_pruebas_nunca_usan_la_base_real():
    with motor_base_datos.connect() as conexion:
        assert conexion.execute(text("SELECT current_database()")).scalar().endswith("_pruebas")


def test_los_modelos_coinciden_con_la_base_migrada():
    """Equivale a «alembic check»: si falla, falta una migración."""
    from alembic.autogenerate import compare_metadata
    from alembic.migration import MigrationContext

    from aplicacion.modelos import ModeloBase

    with motor_base_datos.connect() as conexion:
        diferencias = compare_metadata(MigrationContext.configure(conexion), ModeloBase.metadata)
    assert diferencias == []
