from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine

from aplicacion.configuracion.configuracion_general import obtener_configuracion
from aplicacion.modelos import ModeloBase

# Las migraciones crean y modifican tablas, así que usan al dueño de la base
# (BASE_DATOS_ADMIN_USUARIO) y no el rol limitado con el que trabaja la API.
URL_MIGRACIONES = obtener_configuracion().url_migraciones

if context.config.config_file_name is not None:
    fileConfig(context.config.config_file_name, disable_existing_loggers=False)


def generar_migraciones_sin_conexion() -> None:
    """Genera el SQL de las migraciones sin conectarse a PostgreSQL."""
    context.configure(
        url=URL_MIGRACIONES,
        target_metadata=ModeloBase.metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def ejecutar_migraciones_con_conexion() -> None:
    with create_engine(URL_MIGRACIONES).connect() as conexion:
        context.configure(connection=conexion, target_metadata=ModeloBase.metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    generar_migraciones_sin_conexion()
else:
    ejecutar_migraciones_con_conexion()
