import uuid
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from aplicacion.esquemas.comunes import Monto


class CategoriaPublica(BaseModel):
    id: uuid.UUID
    nombre: str

    model_config = {"from_attributes": True}


class CategoriaCrear(BaseModel):
    nombre: str = Field(min_length=1, max_length=100)

    @field_validator("nombre")
    @classmethod
    def normalizar_nombre(cls, valor: str) -> str:
        # Quita espacios sobrantes; si queda vacío, min_length no lo detecta,
        # así que se rechaza aquí con un mensaje claro.
        valor = " ".join(valor.split())
        if not valor:
            raise ValueError("El nombre de la categoría no puede estar vacío.")
        return valor


class ProductoCrear(BaseModel):
    sku: str = Field(min_length=1, max_length=50)
    nombre: str = Field(min_length=1, max_length=150)
    descripcion: str | None = None
    precio: Decimal = Field(gt=0, max_digits=10, decimal_places=2)
    # Solo lo puede indicar el administrador.
    costo: Decimal | None = Field(default=None, ge=0, max_digits=10, decimal_places=2)
    stock: int = Field(default=0, ge=0)
    stock_minimo: int = Field(default=5, ge=0)
    categoria_id: uuid.UUID | None = None

    @field_validator("sku")
    @classmethod
    def normalizar_sku(cls, valor: str) -> str:
        return valor.strip().upper()

    @field_validator("nombre", "descripcion")
    @classmethod
    def recortar(cls, valor: str | None) -> str | None:
        valor = valor.strip() if valor else valor
        return valor or None


class ProductoActualizar(BaseModel):
    """El stock no se cambia aquí, sino con un movimiento que deja constancia.
    El SKU tampoco: identifica al producto y queda fijo desde que se crea."""

    model_config = {"extra": "forbid"}

    nombre: str | None = Field(default=None, max_length=150)
    descripcion: str | None = None
    categoria_id: uuid.UUID | None = None
    precio: Decimal | None = Field(default=None, gt=0, max_digits=10, decimal_places=2)
    # null explícito = volver a "costo sin registrar".
    costo: Decimal | None = Field(default=None, ge=0, max_digits=10, decimal_places=2)
    stock_minimo: int | None = Field(default=None, ge=0)

    @field_validator("nombre")
    @classmethod
    def exigir_texto(cls, valor: str | None) -> str | None:
        if valor is None:
            return None
        valor = valor.strip()
        if not valor:
            raise ValueError("No puede estar vacío.")
        return valor

    @field_validator("descripcion")
    @classmethod
    def recortar(cls, valor: str | None) -> str | None:
        return (valor.strip() or None) if valor else None


class MovimientoCrear(BaseModel):
    """entrada y salida suman o restan "cantidad"; conteo fija el stock contado."""

    tipo: Literal["entrada", "salida", "conteo"]
    cantidad: int = Field(ge=0, le=1_000_000)
    motivo: str = Field(max_length=200)

    @field_validator("motivo")
    @classmethod
    def exigir_motivo(cls, valor: str) -> str:
        valor = " ".join(valor.split())
        if len(valor) < 3:
            raise ValueError("Escribe el motivo del cambio (mínimo 3 caracteres).")
        return valor


class MovimientoPublico(BaseModel):
    fecha: datetime
    tipo: str
    cantidad: int
    stock_resultante: int
    motivo: str | None
    usuario: str | None


class ProductoPublico(BaseModel):
    id: uuid.UUID
    sku: str
    nombre: str
    descripcion: str | None
    precio: Monto
    costo: Monto | None = Field(default=None, description="Solo se envía al administrador.")
    stock: int
    stock_minimo: int
    categoria: CategoriaPublica | None

    model_config = {"from_attributes": True}


class ResumenInventario(BaseModel):
    total_productos: int
    stock_bajo: int
    valor_inventario: Monto
    agotados: int
