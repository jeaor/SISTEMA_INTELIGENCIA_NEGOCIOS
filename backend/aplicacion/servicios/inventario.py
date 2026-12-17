"""Único lugar donde cambia el stock: cada cambio deja su movimiento."""

import uuid

from sqlalchemy.orm import Session

from aplicacion.modelos import MovimientoStock, Producto, Usuario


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
    sesion.add(MovimientoStock(
        producto_id=producto.id,
        usuario_id=usuario.id,
        venta_id=venta_id,
        tipo=tipo,
        cantidad=cantidad,
        stock_resultante=producto.stock,
        motivo=motivo,
    ))
