from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL

DIRECTORIO_BACKEND = Path(__file__).resolve().parents[2]


class ConfiguracionGeneral(BaseSettings):
    """Valores leídos de las variables de entorno o del archivo .env."""

    model_config = SettingsConfigDict(
        env_file=DIRECTORIO_BACKEND / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    servidor_direccion: str = "127.0.0.1"
    servidor_puerto: int = 8000
    servidor_recarga_automatica: bool = False

    base_datos_servidor: str
    base_datos_puerto: int = 5432
    base_datos_nombre: str
    # Rol con privilegios mínimos con el que se conecta la API (bi_aplicacion).
    base_datos_usuario: str
    base_datos_contrasena: SecretStr

    # Dueño de las tablas (postgres). Solo lo usan las migraciones de Alembic.
    # Si no se define, las migraciones usan el usuario de la API.
    base_datos_admin_usuario: str | None = None
    base_datos_admin_contrasena: SecretStr | None = None

    # Firma de los tokens de sesión. Debe ser larga, aleatoria y secreta.
    clave_secreta: SecretStr
    minutos_expiracion_token: int = 480

    # Permite crear cuentas desde la pantalla de login. Las cuentas creadas así
    # reciben el rol "vendedor", que ve clientes y ventas: por eso está cerrado
    # salvo que se active a propósito en .env.
    registro_publico_habilitado: bool = False

    # Los administradores se crean desde Configuración (solo otro administrador
    # puede hacerlo) o con crear_administrador.py.

    # Páginas /docs, /redoc y /openapi.json, que muestran el mapa completo de la
    # API. Apagadas por defecto: solo se encienden en la computadora de desarrollo.
    documentacion_api_habilitada: bool = False

    # Zona horaria con la que se calculan "hoy", "este mes", etc.
    zona_horaria: str = "America/Lima"

    # Programa pg_dump para las copias de seguridad. Si se omite, se busca en el
    # PATH y en Archivos de programa. Debe ser de la versión de PostgreSQL o superior.
    ruta_pg_dump: str | None = None

    # Token de apisperu.com para traer el nombre por DNI en Nueva Venta. Sin él,
    # el nombre se escribe a mano.
    apisperu_token: SecretStr | None = None

    # Orígenes del navegador que pueden llamar a la API cuando el frontend no lo
    # sirve el propio backend (por ejemplo, Live Server de VS Code).
    origenes_permitidos: list[str] = [
        "http://127.0.0.1:5500",
        "http://localhost:5500",
    ]

    def _url(self, usuario: str, contrasena: SecretStr) -> URL:
        return URL.create(
            drivername="postgresql+psycopg",
            username=usuario,
            password=contrasena.get_secret_value(),
            host=self.base_datos_servidor,
            port=self.base_datos_puerto,
            database=self.base_datos_nombre,
        )

    @property
    def url_base_datos(self) -> URL:
        return self._url(self.base_datos_usuario, self.base_datos_contrasena)

    @property
    def url_migraciones(self) -> URL:
        if self.base_datos_admin_usuario and self.base_datos_admin_contrasena:
            return self._url(self.base_datos_admin_usuario, self.base_datos_admin_contrasena)
        return self.url_base_datos


@lru_cache
def obtener_configuracion() -> ConfiguracionGeneral:
    return ConfiguracionGeneral()
