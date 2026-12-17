from aplicacion.configuracion.base_datos import motor_base_datos
from aplicacion.principal import aplicacion


def test_aplicacion_genera_documentacion():
    assert aplicacion.docs_url == "/docs"
    assert aplicacion.openapi()["info"]["title"] == "Sistema de Inteligencia de Negocios"


def test_motor_utiliza_postgresql_con_psycopg():
    assert motor_base_datos.url.drivername == "postgresql+psycopg"
