"""Cada nueva entidad debe importarse aquí para que Alembic la detecte."""

from aplicacion.modelos.caja import Caja, MovimientoCaja
from aplicacion.modelos.categoria import Categoria
from aplicacion.modelos.cliente import Cliente
from aplicacion.modelos.compra import Compra, DetalleCompra, Proveedor
from aplicacion.modelos.gasto import Gasto
from aplicacion.modelos.modelo_base import ModeloBase
from aplicacion.modelos.movimiento_stock import MovimientoStock
from aplicacion.modelos.negocio import Negocio
from aplicacion.modelos.producto import Producto
from aplicacion.modelos.qr_pago import QrPago
from aplicacion.modelos.usuario import Usuario
from aplicacion.modelos.venta import DetalleVenta, PagoVenta, Venta

__all__ = [
    "Caja", "Categoria", "Cliente", "Compra", "DetalleCompra", "DetalleVenta", "Gasto", "ModeloBase",
    "MovimientoCaja", "MovimientoStock", "Negocio", "PagoVenta", "Producto", "Proveedor", "QrPago", "Usuario", "Venta",
]
