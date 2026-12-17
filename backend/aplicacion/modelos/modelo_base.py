from sqlalchemy import MetaData
from sqlalchemy.orm import DeclarativeBase

# Nombres predecibles para que Alembic pueda modificar o eliminar restricciones.
CONVENCION_NOMBRES = {
    "ix": "indice_%(table_name)s_%(column_0_N_name)s",
    "uq": "unico_%(table_name)s_%(column_0_N_name)s",
    "ck": "verificacion_%(table_name)s_%(constraint_name)s",
    "fk": "foranea_%(table_name)s_%(column_0_N_name)s",
    "pk": "primaria_%(table_name)s",
}


class ModeloBase(DeclarativeBase):
    """Clase de la que heredan todas las entidades de la base de datos."""

    metadata = MetaData(naming_convention=CONVENCION_NOMBRES)
