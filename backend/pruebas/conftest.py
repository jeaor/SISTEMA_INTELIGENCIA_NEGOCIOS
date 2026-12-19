"""Las pruebas trabajan sobre una base de datos propia, nunca sobre la del negocio.

Al empezar, se borra y se vuelve a crear la base «<BASE_DATOS_NOMBRE>_pruebas»
(o la que indique BASE_DATOS_PRUEBAS_NOMBRE) con esquema_inicial.sql, todas
las migraciones y los permisos de rol_aplicacion.sql. Así cada ejecución parte
de los mismos datos y nada de lo que hagan las pruebas toca los datos reales.

Necesita BASE_DATOS_ADMIN_USUARIO y BASE_DATOS_ADMIN_CONTRASENA en .env (el
dueño de las tablas, que puede crear bases) y el programa psql de PostgreSQL.
"""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

DIRECTORIO_BACKEND = Path(__file__).resolve().parents[1]
SUFIJO = "_pruebas"


def _preparar_variables() -> None:
    """Se ejecuta antes de importar la aplicación: la configuración se lee una
    sola vez, así que debe encontrar ya el nombre de la base de pruebas."""
    from aplicacion.configuracion.configuracion_general import ConfiguracionGeneral

    real = ConfiguracionGeneral().base_datos_nombre
    nombre = os.environ.get("BASE_DATOS_PRUEBAS_NOMBRE") or f"{real}{SUFIJO}"
    # Doble seguro: jamás se borra una base que no sea claramente de pruebas.
    if not nombre.endswith(SUFIJO) or nombre == real:
        raise pytest.UsageError(f"La base de pruebas debe terminar en «{SUFIJO}» y no ser la real: {nombre!r}")
    os.environ["BASE_DATOS_NOMBRE"] = nombre
    # Desactiva el registro público aunque .env lo tenga abierto: las pruebas
    # que lo necesitan lo activan ellas mismas.
    os.environ["REGISTRO_PUBLICO_HABILITADO"] = "false"
    # Las pruebas nunca gastan consultas del servicio real de DNI.
    os.environ["APISPERU_TOKEN"] = ""


_preparar_variables()


def _ubicar_psql() -> str:
    encontrado = shutil.which("psql")
    if encontrado:
        return encontrado
    instalados = sorted(
        Path(os.environ.get("ProgramFiles", "C:/Program Files")).glob("PostgreSQL/*/bin/psql.exe"),
        key=lambda ruta: int(ruta.parents[1].name) if ruta.parents[1].name.isdigit() else 0,
    )
    if not instalados:
        raise pytest.UsageError("No se encontró psql. Agregue la carpeta bin de PostgreSQL al PATH.")
    return str(instalados[-1])


def _crear_base_de_pruebas() -> None:
    from alembic import command
    from alembic.config import Config
    from sqlalchemy import create_engine, text

    from aplicacion.configuracion.configuracion_general import obtener_configuracion

    configuracion = obtener_configuracion()
    if not (configuracion.base_datos_admin_usuario and configuracion.base_datos_admin_contrasena):
        raise pytest.UsageError("Faltan BASE_DATOS_ADMIN_USUARIO y BASE_DATOS_ADMIN_CONTRASENA en backend/.env.")
    nombre = configuracion.base_datos_nombre
    assert nombre.endswith(SUFIJO)

    # 1. Base vacía. Se conecta a la base de mantenimiento «postgres».
    url_mantenimiento = configuracion.url_migraciones.set(database="postgres")
    motor = create_engine(url_mantenimiento, isolation_level="AUTOCOMMIT")
    try:
        with motor.connect() as conexion:
            conexion.execute(text(f'DROP DATABASE IF EXISTS "{nombre}" WITH (FORCE)'))
            conexion.execute(text(f'CREATE DATABASE "{nombre}"'))
    except Exception as error:  # noqa: BLE001 - se muestra un mensaje claro
        raise pytest.UsageError(f"No se pudo crear la base de pruebas «{nombre}»: {error}") from error
    finally:
        motor.dispose()

    # 2. Tablas y datos de ejemplo, como en una instalación nueva.
    psql = _ubicar_psql()
    entorno = {**os.environ, "PGPASSWORD": configuracion.base_datos_admin_contrasena.get_secret_value()}
    conexion_psql = [
        psql, "--no-psqlrc", "--quiet", "-v", "ON_ERROR_STOP=1",
        "-h", configuracion.base_datos_servidor, "-p", str(configuracion.base_datos_puerto),
        "-U", configuracion.base_datos_admin_usuario, "-d", nombre,
    ]

    def ejecutar(archivo: str, *variables: str) -> None:
        resultado = subprocess.run(
            [*conexion_psql, *variables, "-f", str(DIRECTORIO_BACKEND / "base_datos" / archivo)],
            env=entorno, capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
        if resultado.returncode != 0:
            raise pytest.UsageError(f"Falló {archivo} en la base de pruebas:\n{resultado.stderr}")

    ejecutar("esquema_inicial.sql")

    # 3. Migraciones posteriores al esquema inicial.
    alembic = Config(str(DIRECTORIO_BACKEND / "migraciones" / "alembic.ini"))
    command.upgrade(alembic, "head")

    # 4. Permisos del rol limitado de la API. Se le pasa la contraseña que ya
    #    tiene en .env, así que no cambia; solo se otorgan permisos en esta base.
    ejecutar("rol_aplicacion.sql", "-v", f"contrasena={configuracion.base_datos_contrasena.get_secret_value()}")


# pytest importa este archivo una vez, antes que los módulos de prueba (que ya
# consultan la base al cargarse).
_crear_base_de_pruebas()
