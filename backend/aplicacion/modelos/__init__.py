"""Cada nueva entidad debe importarse aquí para que Alembic la detecte."""

from aplicacion.modelos.categoria import Categoria
from aplicacion.modelos.cliente import Cliente
from aplicacion.modelos.modelo_base import ModeloBase
from aplicacion.modelos.movimiento_stock import MovimientoStock
from aplicacion.modelos.producto import Producto
from aplicacion.modelos.qr_pago import QrPago
from aplicacion.modelos.usuario import Usuario
from aplicacion.modelos.venta import DetalleVenta, Venta

__all__ = [
    "Categoria", "Cliente", "DetalleVenta", "ModeloBase", "MovimientoStock", "Producto", "QrPago", "Usuario", "Venta",
]
