import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from aplicacion.esquemas.comunes import Monto

MetodoPago = Literal["efectivo", "tarjeta", "transferencia", "yape_plin"]
EstadoVenta = Literal["completado", "pendiente", "anulado"]


class LineaVentaCrear(BaseModel):
    producto_id: uuid.UUID
    cantidad: int = Field(gt=0, le=100_000)


class VentaCrear(BaseModel):
    """El precio y el total no se aceptan del navegador: los calcula el servidor."""

    cliente_id: uuid.UUID | None = None
    metodo_pago: MetodoPago
    estado: Literal["completado", "pendiente"] = "completado"
    lineas: list[LineaVentaCrear] = Field(min_length=1, max_length=200)


class LineaVentaPublica(BaseModel):
    producto: str
    cantidad: int
    precio_unitario: Monto
    subtotal: Monto


class VentaPublica(BaseModel):
    id: uuid.UUID
    codigo: str
    fecha: datetime
    cliente: str | None
    metodo_pago: str
    estado: str
    total: Monto
    lineas: list[LineaVentaPublica]


class PuntoSerie(BaseModel):
    etiqueta: str
    total: Monto


class ResumenVentas(BaseModel):
    ventas_hoy: Monto
    ventas_mes: Monto
    transacciones_mes: int
    metodo_mas_usado: str | None
    flujo_diario: list[PuntoSerie]
