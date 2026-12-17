import hmac
import uuid

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from aplicacion.configuracion.configuracion_general import obtener_configuracion
from aplicacion.modelos import Usuario
from aplicacion.repositorios import usuarios as repositorio_usuarios
from aplicacion.servicios.errores import Conflicto, ErrorNegocio, NoEncontrado
from aplicacion.utilidades.seguridad import (
    crear_token,
    generar_hash,
    huella_contrasena,
    leer_token,
    verificar_contrasena,
)

# Las cuentas creadas desde el login nunca son administradoras: a un
# administrador lo crea otro administrador desde Configuración.
ROL_REGISTRO_PUBLICO = "vendedor"


def crear_usuario(sesion: Session, nombre: str, email: str, contrasena: str, rol: str) -> Usuario:
    usuario = Usuario(
        nombre=nombre,
        email=email.lower(),
        password_hash=generar_hash(contrasena),
        rol=rol,
    )
    sesion.add(usuario)
    try:
        sesion.commit()
    except IntegrityError as error:
        sesion.rollback()
        raise Conflicto("Ya existe una cuenta con ese correo electrónico.") from error
    sesion.refresh(usuario)
    return usuario


def registrar_usuario(sesion: Session, nombre: str, email: str, contrasena: str) -> tuple[str, Usuario]:
    """Crea una cuenta de vendedor desde la pantalla de login y devuelve su token de sesión."""
    if not obtener_configuracion().registro_publico_habilitado:
        raise ErrorNegocio(
            "El registro de nuevas cuentas está desactivado. Pide acceso al administrador.", 403
        )
    usuario = crear_usuario(sesion, nombre, email, contrasena, ROL_REGISTRO_PUBLICO)
    return crear_token(usuario.id, usuario.password_hash), usuario


def iniciar_sesion(sesion: Session, email: str, contrasena: str) -> tuple[str, Usuario]:
    usuario = repositorio_usuarios.obtener_por_email(sesion, email)
    hash_guardado = usuario.password_hash if usuario else None
    if not verificar_contrasena(contrasena, hash_guardado) or usuario is None:
        # Mismo mensaje para email inexistente y contraseña errónea.
        raise ErrorNegocio("Correo o contraseña incorrectos.", 401)
    return crear_token(usuario.id, usuario.password_hash), usuario


def usuario_de_token(sesion: Session, token: str) -> Usuario | None:
    """None si el token no es válido o es anterior al último cambio de contraseña."""
    datos = leer_token(token)
    if datos is None:
        return None
    usuario_id, huella = datos
    usuario = repositorio_usuarios.obtener_por_id(sesion, usuario_id)
    if usuario is None or not hmac.compare_digest(
        huella.encode(), huella_contrasena(usuario.password_hash).encode()
    ):
        return None
    return usuario


def cambiar_rol(sesion: Session, administrador: Usuario, usuario_id: uuid.UUID, rol: str) -> Usuario:
    usuario = repositorio_usuarios.obtener_por_id(sesion, usuario_id)
    if usuario is None:
        raise NoEncontrado("El usuario no existe.")
    if usuario.id == administrador.id:
        # Evita que el último administrador se quite el permiso por error y
        # nadie pueda volver a administrar el sistema.
        raise ErrorNegocio("No puedes cambiar tu propio rol. Pídeselo a otro administrador.", 400)
    usuario.rol = rol
    sesion.commit()
    sesion.refresh(usuario)
    return usuario


def eliminar_usuario(sesion: Session, administrador: Usuario, usuario_id: uuid.UUID) -> None:
    usuario = repositorio_usuarios.obtener_por_id(sesion, usuario_id)
    if usuario is None:
        raise NoEncontrado("El usuario no existe.")
    if usuario.id == administrador.id:
        raise ErrorNegocio("No puedes eliminar tu propia cuenta. Pídeselo a otro administrador.", 400)
    if repositorio_usuarios.tiene_ventas(sesion, usuario_id):
        # Las ventas guardan quién las registró; borrar la cuenta rompería ese historial.
        raise Conflicto(
            "No se puede eliminar: esta cuenta tiene ventas registradas. "
            "Si ya no debe administrar, pásala a vendedor."
        )
    if repositorio_usuarios.tiene_movimientos(sesion, usuario_id):
        raise Conflicto(
            "No se puede eliminar: esta cuenta figura en el historial de stock. "
            "Si ya no debe administrar, pásala a vendedor."
        )
    sesion.delete(usuario)
    try:
        sesion.commit()
    except IntegrityError as error:
        sesion.rollback()
        raise Conflicto(
            "No se puede eliminar: esta cuenta tiene cajas, cobros, compras o gastos registrados. "
            "Si ya no debe administrar, pásala a vendedor."
        ) from error


def cambiar_contrasena(sesion: Session, usuario: Usuario, actual: str, nueva: str) -> str:
    """Cierra las demás sesiones y devuelve un token nuevo para la actual."""
    if not verificar_contrasena(actual, usuario.password_hash):
        raise ErrorNegocio("La contraseña actual no es correcta.", 400)
    if actual == nueva:
        raise ErrorNegocio("La nueva contraseña debe ser distinta de la actual.", 400)
    usuario.password_hash = generar_hash(nueva)
    sesion.commit()
    return crear_token(usuario.id, usuario.password_hash)
