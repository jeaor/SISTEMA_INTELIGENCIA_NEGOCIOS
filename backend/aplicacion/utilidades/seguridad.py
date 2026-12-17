import hashlib
import hmac
import uuid
from datetime import UTC, datetime, timedelta

import bcrypt
import jwt

from aplicacion.configuracion.configuracion_general import obtener_configuracion

ALGORITMO_TOKEN = "HS256"

# Hash válido de una contraseña que nadie conoce. Se verifica contra él cuando
# el email no existe, para que la respuesta tarde lo mismo y no revele qué
# correos están registrados.
_HASH_SEÑUELO = bcrypt.hashpw(b"contrasena-inexistente", bcrypt.gensalt(12))


def generar_hash(contrasena: str) -> str:
    return bcrypt.hashpw(contrasena.encode(), bcrypt.gensalt(12)).decode()


def verificar_contrasena(contrasena: str, hash_guardado: str | None) -> bool:
    candidato = contrasena.encode()[:72]
    if hash_guardado is None:
        bcrypt.checkpw(candidato, _HASH_SEÑUELO)
        return False
    try:
        return bcrypt.checkpw(candidato, hash_guardado.encode())
    except ValueError:
        return False


def huella_contrasena(password_hash: str) -> str:
    """Resumen del hash guardado. Va dentro del token: al cambiar la contraseña
    cambia la huella y todas las sesiones anteriores dejan de valer."""
    clave = obtener_configuracion().clave_secreta.get_secret_value().encode()
    return hmac.new(clave, password_hash.encode(), hashlib.sha256).hexdigest()[:32]


def crear_token(usuario_id: uuid.UUID, password_hash: str) -> str:
    configuracion = obtener_configuracion()
    ahora = datetime.now(UTC)
    contenido = {
        "sub": str(usuario_id),
        "huella": huella_contrasena(password_hash),
        "iat": ahora,
        "exp": ahora + timedelta(minutes=configuracion.minutos_expiracion_token),
    }
    return jwt.encode(contenido, configuracion.clave_secreta.get_secret_value(), ALGORITMO_TOKEN)


def leer_token(token: str) -> tuple[uuid.UUID, str] | None:
    """Devuelve el id del usuario y la huella si el token es auténtico y vigente."""
    try:
        contenido = jwt.decode(
            token,
            obtener_configuracion().clave_secreta.get_secret_value(),
            algorithms=[ALGORITMO_TOKEN],
            options={"require": ["sub", "exp", "huella"]},
        )
        return uuid.UUID(contenido["sub"]), str(contenido["huella"])
    except (jwt.PyJWTError, ValueError):
        return None
