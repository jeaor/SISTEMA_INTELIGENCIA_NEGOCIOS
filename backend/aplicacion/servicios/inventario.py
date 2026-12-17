"""Único lugar donde cambia el stock: cada cambio deja su movimiento."""

import uuid

from sqlalchemy.orm import Session

from aplicacion.modelos import MovimientoStock, Producto, Usuario
from aplicacion.servicios.errores import ErrorNegocio

STOCK_MAXIMO = 2_000_000_000  # Cabe en INTEGER.


def mover(
    sesion: Session,
    producto: Producto,
    cantidad: int,
    tipo: str,
    usuario: Usuario,
    *,
    motivo: str | None = None,
    venta_id: uuid.UUID | None = None,
) -> None:
    """Suma "cantidad" (negativa si sale) al stock y lo anota en el historial.

    El producto debe estar bloqueado por esta transacción o ser nuevo. No hace
    commit: el cambio y su registro se guardan juntos o no se guarda ninguno.
    """
    producto.stock += cantidad
    if producto.stock > STOCK_MAXIMO:
        raise ErrorNegocio(f"El stock de «{producto.nombre}» supera el máximo permitido.", 422)
    sesion.add(MovimientoStock(
        producto_id=producto.id,
        usuario_id=usuario.id,
        venta_id=venta_id,
        tipo=tipo,
        cantidad=cantidad,
        stock_resultante=producto.stock,
        motivo=motivo,
    ))
