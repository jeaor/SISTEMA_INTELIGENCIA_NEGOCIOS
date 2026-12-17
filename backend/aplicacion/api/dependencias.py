from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from aplicacion.configuracion.base_datos import obtener_sesion
from aplicacion.modelos import Usuario
from aplicacion.servicios.autenticacion import usuario_de_token

SesionBD = Annotated[Session, Depends(obtener_sesion)]

_esquema_bearer = HTTPBearer(auto_error=False)


def obtener_usuario_actual(
    sesion: SesionBD,
    credenciales: Annotated[HTTPAuthorizationCredentials | None, Depends(_esquema_bearer)],
) -> Usuario:
    no_autorizado = HTTPException(
        status.HTTP_401_UNAUTHORIZED,
        "La sesión no es válida o ha expirado.",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if credenciales is None:
        raise no_autorizado
    usuario = usuario_de_token(sesion, credenciales.credentials)
    if usuario is None:
        raise no_autorizado
    return usuario


UsuarioActual = Annotated[Usuario, Depends(obtener_usuario_actual)]


def requerir_administrador(usuario: UsuarioActual) -> Usuario:
    """Permite continuar solo a usuarios con rol admin (403 para el resto)."""
    if usuario.rol != "admin":
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "No tienes permiso para esta acción. Solo el administrador puede realizarla.",
        )
    return usuario


UsuarioAdministrador = Annotated[Usuario, Depends(requerir_administrador)]
