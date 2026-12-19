import re
import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field, field_validator

from aplicacion.esquemas.comunes import Monto


class ClienteCrear(BaseModel):
    nombre: str = Field(min_length=1, max_length=150)
    dni: str | None = Field(default=None, max_length=8)
    email: EmailStr | None = Field(default=None, max_length=150)
    telefono: str | None = Field(default=None, max_length=20)

    @field_validator("nombre")
    @classmethod
    def exigir_nombre(cls, valor: str) -> str:
        if not valor.strip():
            raise ValueError("El nombre no puede estar vacío.")
        return valor.strip()

    @field_validator("dni", mode="before")
    @classmethod
    def validar_dni(cls, valor: str | None) -> str | None:
        valor = valor.strip() if isinstance(valor, str) else valor
        if not valor:
            return None
        if not re.fullmatch(r"\d{8}", valor):
            raise ValueError("El DNI debe tener 8 dígitos.")
        return valor

    @field_validator("telefono")
    @classmethod
    def recortar(cls, valor: str | None) -> str | None:
        valor = valor.strip() if valor else valor
        return valor or None

    @field_validator("email", mode="before")
    @classmethod
    def normalizar_email(cls, valor: str | None) -> str | None:
        return valor.strip().lower() or None if isinstance(valor, str) else valor


class ClienteListado(BaseModel):
    id: uuid.UUID
    nombre: str
    dni: str | None
    email: str | None
    telefono: str | None
    created_at: datetime
    compras: int
    ultima_compra: datetime | None
    total_gastado: Monto
    deuda: Monto


class ConsultaDni(BaseModel):
    estado: Literal["encontrado", "no_encontrado", "no_disponible", "no_configurado"]
    nombre: str | None = None


class ResumenClientes(BaseModel):
    total_clientes: int
    nuevos_mes: int
    clientes_frecuentes: int
    ticket_promedio: Monto
