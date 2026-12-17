"""Proveedores, compras de mercadería y gastos del negocio."""

import uuid
from collections.abc import Sequence
from decimal import Decimal

from sqlalchemy import exists, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from aplicacion.esquemas.compras import CompraCrear, CompraPublica, GastoCrear, LineaCompraPublica, ProveedorDatos
from aplicacion.modelos import Caja, Compra, DetalleCompra, Gasto, MovimientoCaja, Proveedor, Usuario
from aplicacion.repositorios import catalogo as repositorio_catalogo
from aplicacion.servicios import caja, inventario
from aplicacion.servicios.errores import Conflicto, ErrorNegocio, NoEncontrado

TOTAL_MAXIMO = Decimal("99999999.99")


# ------------------------------------------------------------- Proveedores

def listar_proveedores(sesion: Session) -> Sequence[Proveedor]:
    return sesion.scalars(select(Proveedor).order_by(Proveedor.nombre)).all()


def guardar_proveedor(sesion: Session, datos: ProveedorDatos, proveedor_id: uuid.UUID | None = None) -> Proveedor:
    """Crea el proveedor o, si recibe un id, corrige sus datos."""
    proveedor = sesion.get(Proveedor, proveedor_id) if proveedor_id else Proveedor()
    if proveedor is None:
        raise NoEncontrado("El proveedor no existe.")
    for campo, valor in datos.model_dump().items():
        setattr(proveedor, campo, valor)
    sesion.add(proveedor)
    try:
        sesion.commit()
    except IntegrityError as error:
        sesion.rollback()
        raise Conflicto("Ya existe un proveedor con ese nombre o RUC.") from error
    return proveedor


def eliminar_proveedor(sesion: Session, proveedor_id: uuid.UUID) -> None:
    proveedor = sesion.get(Proveedor, proveedor_id)
    if proveedor is None:
        raise NoEncontrado("El proveedor no existe.")
    if sesion.scalar(select(exists().where(Compra.proveedor_id == proveedor_id))):
        raise Conflicto("No se puede eliminar: el proveedor tiene compras registradas.")
    sesion.delete(proveedor)
    sesion.commit()


# ----------------------------------------------------------------- Compras

def a_publica(compra: Compra) -> CompraPublica:
    return CompraPublica(
        id=compra.id, fecha=compra.fecha, proveedor=compra.proveedor.nombre,
        comprobante=compra.comprobante, total=compra.total,
        lineas=[
            LineaCompraPublica(producto=d.producto.nombre, cantidad=d.cantidad, costo_unitario=d.costo_unitario)
            for d in compra.detalles
        ],
    )


def listar_compras(sesion: Session, limite: int, desplazamiento: int) -> list[CompraPublica]:
    compras = sesion.scalars(
        select(Compra).options(selectinload(Compra.detalles))
        .order_by(Compra.fecha.desc(), Compra.id.desc()).limit(limite).offset(desplazamiento)
    )
    return [a_publica(compra) for compra in compras]


def _motivo(compra: Compra) -> str:
    return f"{compra.proveedor.nombre} {compra.comprobante or ''}".strip()[:170]


def registrar_compra(sesion: Session, datos: CompraCrear, usuario: Usuario) -> CompraPublica:
    """Suma el stock y deja como costo del producto el de esta compra."""
    proveedor = sesion.get(Proveedor, datos.proveedor_id)
    if proveedor is None:
        raise ErrorNegocio("El proveedor seleccionado no existe.", 422)
    ids = [linea.producto_id for linea in datos.lineas]
    if len(set(ids)) != len(ids):
        raise ErrorNegocio("Hay un producto repetido en la compra.", 422)
    productos = repositorio_catalogo.productos_para_venta(sesion, ids)
    if len(productos) != len(ids):
        raise ErrorNegocio("Uno de los productos seleccionados no existe.", 422)
    total = sum((linea.cantidad * linea.costo_unitario for linea in datos.lineas), Decimal(0))
    if total > TOTAL_MAXIMO:
        raise ErrorNegocio("El total de la compra supera el máximo permitido.", 422)

    compra = Compra(
        proveedor=proveedor, usuario_id=usuario.id, comprobante=datos.comprobante, total=total,
        detalles=[
            DetalleCompra(producto=productos[linea.producto_id], cantidad=linea.cantidad,
                          costo_unitario=linea.costo_unitario)
            for linea in datos.lineas
        ],
    )
    sesion.add(compra)
    motivo = _motivo(compra)
    for linea in datos.lineas:
        producto = productos[linea.producto_id]
        producto.costo = linea.costo_unitario
        inventario.mover(sesion, producto, linea.cantidad, "compra", usuario, motivo=motivo)
    sesion.commit()
    return a_publica(compra)


def eliminar_compra(sesion: Session, compra_id: uuid.UUID, usuario: Usuario) -> None:
    """Corrige una compra mal registrada: retira del stock lo que había sumado."""
    compra = sesion.scalar(select(Compra).where(Compra.id == compra_id).with_for_update(of=Compra))
    if compra is None:
        raise NoEncontrado("La compra no existe.")
    productos = repositorio_catalogo.productos_para_venta(sesion, [d.producto_id for d in compra.detalles])
    for detalle in compra.detalles:
        producto = productos[detalle.producto_id]
        if producto.stock < detalle.cantidad:
            raise Conflicto(
                f"No se puede eliminar: de «{producto.nombre}» quedan {producto.stock} "
                f"y la compra fue de {detalle.cantidad}."
            )
    for detalle in compra.detalles:
        inventario.mover(
            sesion, productos[detalle.producto_id], -detalle.cantidad, "compra", usuario,
            motivo=f"Compra eliminada: {_motivo(compra)}",
        )
    sesion.delete(compra)
    sesion.commit()


# ------------------------------------------------------------------ Gastos

def listar_gastos(sesion: Session, limite: int, desplazamiento: int) -> Sequence[Gasto]:
    return sesion.scalars(
        select(Gasto).order_by(Gasto.fecha.desc(), Gasto.id.desc()).limit(limite).offset(desplazamiento)
    ).all()


def registrar_gasto(sesion: Session, datos: GastoCrear, usuario: Usuario) -> Gasto:
    if datos.fecha > sesion.scalar(select(func.current_date())):
        raise ErrorNegocio("La fecha del gasto no puede ser futura.", 422)
    gasto = Gasto(**datos.model_dump(exclude={"desde_caja"}), usuario_id=usuario.id)
    if datos.desde_caja:
        motivo = f"Gasto: {datos.descripcion or datos.categoria}"[:200]
        gasto.movimiento_caja_id = caja.mover(sesion, usuario, -datos.monto, motivo).id
    sesion.add(gasto)
    sesion.commit()
    return gasto


def eliminar_gasto(sesion: Session, gasto_id: uuid.UUID) -> None:
    gasto = sesion.scalar(select(Gasto).where(Gasto.id == gasto_id).with_for_update())
    if gasto is None:
        raise NoEncontrado("El gasto no existe.")
    if gasto.movimiento_caja_id:
        # Se bloquea la caja para que no se cierre mientras se repone el efectivo.
        turno = sesion.scalar(
            select(Caja).join(MovimientoCaja, MovimientoCaja.caja_id == Caja.id)
            .where(MovimientoCaja.id == gasto.movimiento_caja_id).with_for_update(of=Caja)
        )
        if turno.cerrada_en is not None:
            raise Conflicto("No se puede eliminar: salió de una caja que ya se cerró.")
        sesion.add(MovimientoCaja(caja_id=turno.id, monto=gasto.monto, motivo=f"Gasto eliminado: {gasto.categoria}"))
    sesion.delete(gasto)
    sesion.commit()
