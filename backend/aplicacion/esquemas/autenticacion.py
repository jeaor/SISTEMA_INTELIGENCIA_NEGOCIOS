import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field, field_validator


class SolicitudRegistro(BaseModel):
    """Registro público desde el login: siempre crea una cuenta de vendedor."""

    # Un campo "rol" (o cualquier otro desconocido) se rechaza con 422 en vez de
    # ignorarse en silencio: desde el login no se puede pedir ser administrador.
    model_config = {"extra": "forbid"}

    nombre: str = Field(min_length=1, max_length=100)
    email: EmailStr = Field(max_length=150)
    # bcrypt solo usa los primeros 72 bytes; se limita para evitar sorpresas.
    contrasena: str = Field(min_length=8, max_length=72)

    @field_validator("nombre")
    @classmethod
    def recortar_nombre(cls, valor: str) -> str:
        valor = " ".join(valor.split())
        if not valor:
            raise ValueError("El nombre no puede estar vacío.")
        return valor

    @field_validator("email", mode="before")
    @classmethod
    def normalizar_email(cls, valor: object) -> object:
        return valor.strip().lower() if isinstance(valor, str) else valor


class SolicitudInicioSesion(BaseModel):
    email: EmailStr
    contrasena: str = Field(min_length=1, max_length=128)


class UsuarioPublico(BaseModel):
    id: uuid.UUID
    nombre: str
    email: str
    rol: str

    model_config = {"from_attributes": True}


class RespuestaInicioSesion(BaseModel):
    token: str
    usuario: UsuarioPublico


class SolicitudCambioContrasena(BaseModel):
    contrasena_actual: str = Field(min_length=1, max_length=128)
    # bcrypt solo usa los primeros 72 bytes; se limita para evitar sorpresas.
    contrasena_nueva: str = Field(min_length=8, max_length=72)


class SolicitudRespaldo(BaseModel):
    contrasena: str = Field(min_length=1, max_length=128)


Rol = Literal["vendedor", "admin"]


class SolicitudCrearUsuario(SolicitudRegistro):
    """Alta de una cuenta por un administrador, desde Configuración."""

    rol: Rol


class SolicitudCambioRol(BaseModel):
    rol: Rol


class UsuarioDetalle(UsuarioPublico):
    created_at: datetime
