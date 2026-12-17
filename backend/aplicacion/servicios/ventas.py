"""Registro y anulación de ventas, con control de stock transaccional."""

import uuid
from collections import Counter
from decimal import Decimal

from sqlalchemy.orm import Session

from aplicacion.esquemas.ventas import LineaVentaPublica, VentaCrear, VentaPublica
from aplicacion.modelos import DetalleVenta, Usuario, Venta
from aplicacion.repositorios import catalogo as repositorio_catalogo
from aplicacion.repositorios import ventas as repositorio_ventas
from aplicacion.servicios import inventario
from aplicacion.servicios.errores import Conflicto, ErrorNegocio, NoEncontrado

# Máximo que admite ventas.total, NUMERIC(10,2).
TOTAL_MAXIMO = Decimal("99999999.99")


def codigo_venta(venta_id: uuid.UUID) -> str:
    # Los primeros dígitos de un UUID v7 son la marca de tiempo y se repiten
    # entre ventas cercanas; los últimos son aleatorios y sirven como código.
    return f"V-{venta_id.hex[-8:].upper()}"


def a_publica(venta: Venta) -> VentaPublica:
    return VentaPublica(
        id=venta.id,
        codigo=codigo_venta(venta.id),
        fecha=venta.fecha,
        cliente=venta.cliente.nombre if venta.cliente else None,
        metodo_pago=venta.metodo_pago,
        estado=venta.estado,
        total=venta.total,
        lineas=[
            LineaVentaPublica(
                producto=detalle.producto.nombre,
                cantidad=detalle.cantidad,
                precio_unitario=detalle.precio_unitario,
                subtotal=detalle.subtotal,
            )
            for detalle in venta.detalles
        ],
    )


def registrar(sesion: Session, datos: VentaCrear, usuario: Usuario) -> Venta:
    if datos.cliente_id and repositorio_catalogo.obtener_cliente(sesion, datos.cliente_id) is None:
        raise ErrorNegocio("El cliente seleccionado no existe.", 422)

    # Si el mismo producto llega en varias líneas, se suman las cantidades.
    cantidades: Counter[uuid.UUID] = Counter()
    for linea in datos.lineas:
        cantidades[linea.producto_id] += linea.cantidad

    productos = repositorio_catalogo.productos_para_venta(sesion, list(cantidades))
    detalles: list[DetalleVenta] = []
    total = Decimal("0.00")
    for producto_id, cantidad in cantidades.items():
        producto = productos.get(producto_id)
        if producto is None:
            raise ErrorNegocio("Uno de los productos seleccionados no existe.", 422)
        if producto.stock < cantidad:
            raise Conflicto(
                f"Stock insuficiente de «{producto.nombre}»: "
                f"disponible {producto.stock}, solicitado {cantidad}."
            )
        # El precio sale de la base de datos, nunca del navegador.
        subtotal = producto.precio * cantidad
        total += subtotal
        detalles.append(
            DetalleVenta(
                producto=producto,
                cantidad=cantidad,
                precio_unitario=producto.precio,
                subtotal=subtotal,
                costo_unitario=producto.costo,
            )
        )
    if total > TOTAL_MAXIMO:
        raise ErrorNegocio("El total de la venta supera el máximo permitido.", 422)

    venta = Venta(
        cliente_id=datos.cliente_id,
        usuario_id=usuario.id,
        metodo_pago=datos.metodo_pago,
        estado=datos.estado,
        total=total,
        detalles=detalles,
    )
    sesion.add(venta)
    sesion.flush()  # Asigna el id que guardan los movimientos.
    for producto_id, cantidad in cantidades.items():
        inventario.mover(
            sesion, productos[producto_id], -cantidad, "venta", usuario,
            motivo=f"Venta {codigo_venta(venta.id)}", venta_id=venta.id,
        )
    sesion.commit()
    return repositorio_ventas.obtener(sesion, venta.id)


def anular(sesion: Session, venta_id: uuid.UUID, usuario: Usuario) -> Venta:
    venta = repositorio_ventas.obtener_bloqueada(sesion, venta_id)
    if venta is None:
        raise NoEncontrado("La venta no existe.")
    if venta.estado == "anulado":
        raise Conflicto("La venta ya estaba anulada.")
    # Devolver al inventario lo que salió con esta venta, con los productos
    # bloqueados para no pisar ventas simultáneas.
    productos = repositorio_catalogo.productos_para_venta(sesion, [d.producto_id for d in venta.detalles])
    for detalle in venta.detalles:
        inventario.mover(
            sesion, productos[detalle.producto_id], detalle.cantidad, "anulacion", usuario,
            motivo=f"Anulación de {codigo_venta(venta.id)}", venta_id=venta.id,
        )
    venta.estado = "anulado"
    sesion.commit()
    sesion.expire_all()
    return repositorio_ventas.obtener(sesion, venta_id)
