from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field

from aplicacion.esquemas.comunes import Monto, MontoPositivo, Ruc, texto, vacio_a_nulo

Opcional = BeforeValidator(vacio_a_nulo)


class NegocioPublico(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    nombre: str
    ruc: str | None
    direccion: str | None
    telefono: str | None
    mensaje_ticket: str | None
    meta_mensual: Monto | None
    descuento_vendedor: Monto


class NegocioActualizar(BaseModel):
    """Solo se cambian los campos enviados; los valores por defecto no se usan."""

    model_config = ConfigDict(extra="forbid")

    nombre: texto(150) = ""
    ruc: Annotated[Ruc | None, Opcional] = None
    direccion: Annotated[texto(200) | None, Opcional] = None
    telefono: Annotated[texto(20) | None, Opcional] = None
    mensaje_ticket: Annotated[texto(200) | None, Opcional] = None
    meta_mensual: MontoPositivo | None = None
    descuento_vendedor: Annotated[Decimal, Field(ge=0, le=100, decimal_places=2)] = Decimal(10)


class Aviso(BaseModel):
    tipo: str
    titulo: str
    detalle: str
    pagina: str
