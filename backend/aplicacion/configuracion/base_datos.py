from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from aplicacion.configuracion.configuracion_general import obtener_configuracion

# La conexión se abre al ejecutar la primera consulta, no al crear el motor.
_configuracion = obtener_configuracion()

# La zona horaria de la sesión hace que now(), date_trunc() y las fechas
# devueltas se expresen en la hora local del negocio y no en UTC.
motor_base_datos = create_engine(
    _configuracion.url_base_datos,
    pool_pre_ping=True,
    connect_args={"options": f"-c timezone={_configuracion.zona_horaria}"},
)

FabricaSesiones = sessionmaker(bind=motor_base_datos)


def obtener_sesion() -> Generator[Session, None, None]:
    """Entrega una sesión por solicitud y la cierra al terminar."""
    with FabricaSesiones() as sesion:
        yield sesion
