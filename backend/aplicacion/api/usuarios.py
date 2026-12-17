"""Gestión de cuentas desde Configuración. Todo exige rol de administrador."""

import uuid

from fastapi import APIRouter, status

from aplicacion.api.dependencias import SesionBD, UsuarioAdministrador
from aplicacion.esquemas.autenticacion import SolicitudCambioRol, SolicitudCrearUsuario, UsuarioDetalle
from aplicacion.repositorios import usuarios as repositorio
from aplicacion.servicios import autenticacion as servicio

enrutador = APIRouter(prefix="/usuarios", tags=["Usuarios"])


@enrutador.get("", response_model=list[UsuarioDetalle])
def listar(sesion: SesionBD, _: UsuarioAdministrador):
    return repositorio.listar(sesion)


@enrutador.post("", status_code=status.HTTP_201_CREATED, response_model=UsuarioDetalle)
def crear(datos: SolicitudCrearUsuario, sesion: SesionBD, _: UsuarioAdministrador):
    """Crea una cuenta de vendedor o de administrador. No cambia la sesión de quien la crea."""
    return servicio.crear_usuario(sesion, datos.nombre, datos.email, datos.contrasena, datos.rol)


@enrutador.patch("/{usuario_id}/rol", response_model=UsuarioDetalle)
def cambiar_rol(usuario_id: uuid.UUID, datos: SolicitudCambioRol, sesion: SesionBD, administrador: UsuarioAdministrador):
    return servicio.cambiar_rol(sesion, administrador, usuario_id, datos.rol)


@enrutador.delete("/{usuario_id}", status_code=status.HTTP_204_NO_CONTENT)
def eliminar(usuario_id: uuid.UUID, sesion: SesionBD, administrador: UsuarioAdministrador):
    servicio.eliminar_usuario(sesion, administrador, usuario_id)
