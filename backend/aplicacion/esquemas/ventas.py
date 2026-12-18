import uuid
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from aplicacion.esquemas.comunes import Monto, MontoNoNegativo, MontoPositivo

MetodoPago = Literal["efectivo", "tarjeta", "transferencia", "yape_plin"]
# "credito" no es una forma de cobrar: la venta queda pendiente hasta los abonos.
MetodoVenta = Literal["efectivo", "tarjeta", "transferencia", "yape_plin", "credito"]
EstadoVenta = Literal["completado", "pendiente", "anulado"]


class LineaVentaCrear(BaseModel):
    producto_id: uuid.UUID
    cantidad: int = Field(gt=0, le=100_000)


class VentaCrear(BaseModel):
    """El precio y el total no se aceptan del navegador: los calcula el servidor."""

    model_config = ConfigDict(extra="forbid")

    cliente_id: uuid.UUID | None = None
    metodo_pago: MetodoVenta
    descuento: MontoNoNegativo = Field(default=Decimal(0), description="Monto que se resta al subtotal.")
    lineas: list[LineaVentaCrear] = Field(min_length=1, max_length=200)


class AbonoCrear(BaseModel):
    metodo_pago: MetodoPago
    monto: MontoPositivo


class Reembolso(BaseModel):
    """Cómo se devuelve el dinero; si falta, igual que se pagó la venta."""

    metodo_pago: MetodoPago | None = None


class LineaDevolucion(BaseModel):
    detalle_id: uuid.UUID
    cantidad: int = Field(gt=0, le=100_000)


class DevolucionCrear(Reembolso):
    lineas: list[LineaDevolucion] = Field(min_length=1, max_length=200)


class LineaVentaPublica(BaseModel):
    id: uuid.UUID
    producto: str
    cantidad: int
    cantidad_devuelta: int
    precio_unitario: Monto
    subtotal: Monto


class PagoPublico(BaseModel):
    fecha: datetime
    metodo_pago: str
    monto: Monto


class VentaPublica(BaseModel):
    id: uuid.UUID
    codigo: str
    fecha: datetime
    cliente: str | None
    cliente_dni: str | None
    cliente_telefono: str | None
    vendedor: str
    metodo_pago: str
    estado: str
    subtotal: Monto
    descuento: Monto
    devuelto: Monto
    total: Monto
    pagado: Monto
    saldo: Monto
    lineas: list[LineaVentaPublica]
    pagos: list[PagoPublico]


class PuntoSerie(BaseModel):
    etiqueta: str
    total: Monto


class ResumenVentas(BaseModel):
    ventas_hoy: Monto
    ventas_mes: Monto
    transacciones_mes: int
    metodo_mas_usado: str | None
    por_cobrar: Monto
    flujo_diario: list[PuntoSerie]
