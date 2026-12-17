"""Acceso a clientes, categorías y productos."""

import uuid
from collections.abc import Sequence

from sqlalchemy import exists, func, or_, select
from sqlalchemy.orm import Session

from aplicacion.modelos import Categoria, Cliente, DetalleCompra, DetalleVenta, MovimientoStock, Producto, Venta


def listar_categorias(sesion: Session) -> Sequence[Categoria]:
    return sesion.scalars(select(Categoria).order_by(Categoria.nombre)).all()


def existe_categoria(sesion: Session, nombre: str) -> bool:
    """Compara sin distinguir mayúsculas: «Bebidas» y «bebidas» son la misma."""
    return bool(sesion.scalar(
        select(exists().where(func.lower(Categoria.nombre) == nombre.lower()))
    ))


def listar_productos(
    sesion: Session, patron: str | None, categoria_id: uuid.UUID | None, limite: int, desplazamiento: int
) -> Sequence[Producto]:
    # El id desempata: sin él, las páginas podrían repetir u omitir filas.
    consulta = (
        select(Producto).order_by(Producto.nombre, Producto.id).limit(limite).offset(desplazamiento)
    )
    if patron:
        consulta = consulta.where(or_(Producto.sku.ilike(patron), Producto.nombre.ilike(patron)))
    if categoria_id:
        consulta = consulta.where(Producto.categoria_id == categoria_id)
    return sesion.scalars(consulta).unique().all()


def productos_para_venta(sesion: Session, ids: list[uuid.UUID]) -> dict[uuid.UUID, Producto]:
    """Bloquea las filas (FOR UPDATE) para que dos ventas simultáneas no vendan
    el mismo stock. El orden por id evita interbloqueos entre transacciones.

    populate_existing relee los productos que la sesión ya tuviera cargados: sin
    eso se calcularía con un stock anterior al bloqueo."""
    consulta = (
        select(Producto)
        .where(Producto.id.in_(ids))
        .order_by(Producto.id)
        .with_for_update(of=Producto)
        .execution_options(populate_existing=True)
    )
    return {producto.id: producto for producto in sesion.scalars(consulta).unique()}


def listar_movimientos(sesion: Session, producto_id: uuid.UUID, limite: int) -> Sequence[MovimientoStock]:
    return sesion.scalars(
        select(MovimientoStock)
        .where(MovimientoStock.producto_id == producto_id)
        .order_by(MovimientoStock.fecha.desc(), MovimientoStock.id.desc())
        .limit(limite)
    ).all()


def producto_tiene_ventas(sesion: Session, producto_id: uuid.UUID) -> bool:
    return bool(sesion.scalar(select(exists().where(DetalleVenta.producto_id == producto_id))))


def producto_tiene_compras(sesion: Session, producto_id: uuid.UUID) -> bool:
    return bool(sesion.scalar(select(exists().where(DetalleCompra.producto_id == producto_id))))


def cliente_tiene_ventas(sesion: Session, cliente_id: uuid.UUID) -> bool:
    return bool(sesion.scalar(select(exists().where(Venta.cliente_id == cliente_id))))


def obtener_cliente(sesion: Session, cliente_id: uuid.UUID) -> Cliente | None:
    return sesion.get(Cliente, cliente_id)
