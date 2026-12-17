import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator

from aplicacion.esquemas.comunes import Monto, MontoNoNegativo, MontoPositivo, texto, vacio_a_nulo


class CajaAbrir(BaseModel):
    monto_inicial: MontoNoNegativo


class CajaMovimientoCrear(BaseModel):
    tipo: Literal["ingreso", "retiro"]
    monto: MontoPositivo
    motivo: texto(200)


class CajaCerrar(BaseModel):
    monto_contado: MontoNoNegativo
    nota: Annotated[texto(200) | None, BeforeValidator(vacio_a_nulo)] = None


class MovimientoCajaPublico(BaseModel):
    fecha: datetime
    motivo: str
    monto: Monto


class CajaPublica(BaseModel):
    id: uuid.UUID
    usuario: str
    abierta_en: datetime
    cerrada_en: datetime | None
    monto_inicial: Monto
    cobros: Monto
    reembolsos: Monto
    ingresos: Monto
    retiros: Monto
    esperado: Monto
    contado: Monto | None
    diferencia: Monto | None
    nota: str | None
    movimientos: list[MovimientoCajaPublico] = []
