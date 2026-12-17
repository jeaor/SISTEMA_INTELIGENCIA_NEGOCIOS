"""Copia de seguridad completa de la base de datos, hecha con pg_dump."""

import logging
import os
import re
import shutil
import subprocess
from pathlib import Path
from threading import Lock

from aplicacion.configuracion.configuracion_general import obtener_configuracion
from aplicacion.modelos import Usuario
from aplicacion.servicios.errores import Conflicto, ErrorNegocio
from aplicacion.utilidades.seguridad import verificar_contrasena

registro = logging.getLogger(__name__)

SEGUNDOS_MAXIMOS = 300
_en_curso = Lock()


def _version(ruta: Path) -> int:
    numero = re.match(r"\d+", ruta.parents[1].name)
    return int(numero.group()) if numero else 0


def _ubicar_pg_dump() -> str:
    """RUTA_PG_DUMP, el PATH o la instalación de Windows más reciente."""
    configurada = obtener_configuracion().ruta_pg_dump
    if configurada:
        return configurada
    instaladas = Path(os.environ.get("ProgramFiles", "C:/Program Files")).glob("PostgreSQL/*/bin/pg_dump.exe")
    encontrada = shutil.which("pg_dump") or max(instaladas, key=_version, default=None)
    if encontrada is None:
        raise ErrorNegocio("No se encontró pg_dump en el servidor. Indica su ubicación en RUTA_PG_DUMP.", 500)
    return str(encontrada)


def generar(administrador: Usuario, contrasena: str) -> bytes:
    """Devuelve la copia en el formato comprimido de PostgreSQL (pg_restore).

    Contiene todos los datos del negocio, así que se vuelve a pedir la
    contraseña: una sesión olvidada abierta no basta para llevársela.
    """
    if not verificar_contrasena(contrasena, administrador.password_hash):
        raise ErrorNegocio("La contraseña no es correcta.", 400)
    if not _en_curso.acquire(blocking=False):
        raise Conflicto("Ya se está generando otra copia. Espera a que termine.")
    try:
        return _ejecutar_pg_dump()
    finally:
        _en_curso.release()


def _ejecutar_pg_dump() -> bytes:
    configuracion = obtener_configuracion()
    orden = [
        _ubicar_pg_dump(), "--format=custom", "--no-password",
        "--host", configuracion.base_datos_servidor,
        "--port", str(configuracion.base_datos_puerto),
        "--username", configuracion.base_datos_usuario,
        "--dbname", configuracion.base_datos_nombre,
    ]
    # La contraseña va por el entorno: en los argumentos la vería cualquier proceso.
    entorno = {**os.environ, "PGPASSWORD": configuracion.base_datos_contrasena.get_secret_value()}
    try:
        # Se espera el resultado completo: una copia a medias nunca se entrega.
        resultado = subprocess.run(orden, env=entorno, capture_output=True, timeout=SEGUNDOS_MAXIMOS)
    except (OSError, subprocess.TimeoutExpired) as error:
        registro.error("No se pudo ejecutar pg_dump: %s", type(error).__name__)
        raise ErrorNegocio("No se pudo generar la copia de seguridad.", 500) from error
    if resultado.returncode != 0:
        registro.error("pg_dump falló: %s", resultado.stderr.decode(errors="replace").strip())
        raise ErrorNegocio("No se pudo generar la copia de seguridad. El motivo está en el registro del servidor.", 500)
    return resultado.stdout
