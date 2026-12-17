import uuid
from datetime import date, datetime
from typing import Annotated

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field

from aplicacion.esquemas.comunes import Monto, MontoNoNegativo, MontoPositivo, Ruc, texto, vacio_a_nulo

Opcional = BeforeValidator(vacio_a_nulo)


class ProveedorDatos(BaseModel):
    nombre: texto(150)
    ruc: Annotated[Ruc | None, Opcional] = None
    telefono: Annotated[texto(20) | None, Opcional] = None


class ProveedorPublico(ProveedorDatos):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID


class LineaCompraCrear(BaseModel):
    producto_id: uuid.UUID
    cantidad: int = Field(gt=0, le=100_000)
    costo_unitario: MontoNoNegativo


class CompraCrear(BaseModel):
    proveedor_id: uuid.UUID
    comprobante: Annotated[texto(50) | None, Opcional] = None
    lineas: list[LineaCompraCrear] = Field(min_length=1, max_length=200)


class LineaCompraPublica(BaseModel):
    producto: str
    cantidad: int
    costo_unitario: Monto


class CompraPublica(BaseModel):
    id: uuid.UUID
    fecha: datetime
    proveedor: str
    comprobante: str | None
    total: Monto
    lineas: list[LineaCompraPublica]


class GastoCrear(BaseModel):
    fecha: date
    categoria: texto(50)
    descripcion: Annotated[texto(200) | None, Opcional] = None
    monto: MontoPositivo
    desde_caja: bool = False


class GastoPublico(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    fecha: date
    categoria: str
    descripcion: str | None
    monto: Monto
    movimiento_caja_id: uuid.UUID | None
