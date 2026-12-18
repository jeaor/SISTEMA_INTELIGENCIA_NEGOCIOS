"""Ventas, cobros, devoluciones y anulaciones: stock y dinero en la misma transacción."""

import uuid
from collections import Counter
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy.orm import Session

from aplicacion.esquemas.ventas import (
    AbonoCrear,
    DevolucionCrear,
    LineaVentaPublica,
    PagoPublico,
    VentaCrear,
    VentaPublica,
)
from aplicacion.modelos import DetalleVenta, Negocio, PagoVenta, Usuario, Venta
from aplicacion.repositorios import catalogo as repositorio_catalogo
from aplicacion.repositorios import ventas as repositorio_ventas
from aplicacion.servicios import caja as servicio_caja
from aplicacion.servicios import inventario
from aplicacion.servicios.errores import Conflicto, ErrorNegocio, NoEncontrado

# Máximo que admite ventas.total, NUMERIC(10,2).
TOTAL_MAXIMO = Decimal("99999999.99")


def codigo_venta(venta_id: uuid.UUID) -> str:
    # Los primeros dígitos de un UUID v7 son la marca de tiempo y se repiten
    # entre ventas cercanas; los últimos son aleatorios y sirven como código.
    return f"V-{venta_id.hex[-8:].upper()}"


def _centimos(monto: Decimal) -> Decimal:
    return monto.quantize(Decimal("0.01"), ROUND_HALF_UP)


def pagado(venta: Venta) -> Decimal:
    return sum((pago.monto for pago in venta.pagos), Decimal("0.00"))


def a_publica(venta: Venta) -> VentaPublica:
    cobrado = pagado(venta)
    return VentaPublica(
        id=venta.id,
        codigo=codigo_venta(venta.id),
        fecha=venta.fecha,
        cliente=venta.cliente.nombre if venta.cliente else None,
        cliente_dni=venta.cliente.dni if venta.cliente else None,
        cliente_telefono=venta.cliente.telefono if venta.cliente else None,
        vendedor=venta.usuario.nombre,
        metodo_pago=venta.metodo_pago,
        estado=venta.estado,
        subtotal=sum((d.subtotal for d in venta.detalles), Decimal(0)),
        descuento=sum((d.descuento for d in venta.detalles), Decimal(0)),
        devuelto=sum((d.monto_devuelto for d in venta.detalles), Decimal(0)),
        total=venta.total,
        pagado=cobrado,
        saldo=venta.total - cobrado if venta.estado == "pendiente" else Decimal(0),
        lineas=[
            LineaVentaPublica(
                id=detalle.id,
                producto=detalle.producto.nombre,
                cantidad=detalle.cantidad,
                cantidad_devuelta=detalle.cantidad_devuelta,
                precio_unitario=detalle.precio_unitario,
                subtotal=detalle.subtotal,
            )
            for detalle in venta.detalles
        ],
        pagos=[PagoPublico(fecha=p.fecha, metodo_pago=p.metodo_pago, monto=p.monto) for p in venta.pagos],
    )


def _repartir_descuento(sesion: Session, detalles: list[DetalleVenta], descuento: Decimal, usuario: Usuario) -> None:
    """Reparte el descuento entre las líneas según su importe, sin perder céntimos."""
    if not descuento:
        return
    subtotal = sum((d.subtotal for d in detalles), Decimal(0))
    if descuento > subtotal:
        raise ErrorNegocio("El descuento no puede ser mayor que el importe de la venta.", 422)
    if usuario.rol != "admin":
        maximo = sesion.get(Negocio, 1).descuento_vendedor
        if descuento * 100 > subtotal * maximo:
            raise ErrorNegocio(f"Tu descuento máximo es {maximo:g} %. Pide al administrador uno mayor.", 403)
    # Se redondea el acumulado, no cada línea: así la suma siempre es exacta.
    acumulado = repartido = Decimal(0)
    for detalle in detalles:
        acumulado += detalle.subtotal
        hasta_aqui = _centimos(descuento * acumulado / subtotal)
        detalle.descuento = hasta_aqui - repartido
        repartido = hasta_aqui


def _cobrar(sesion: Session, venta: Venta, usuario: Usuario, metodo: str, monto: Decimal) -> None:
    """Anota un cobro (+) o reembolso (-). El efectivo pasa por la caja abierta."""
    caja = servicio_caja.abierta(sesion, usuario) if metodo == "efectivo" else None
    sesion.add(PagoVenta(
        venta_id=venta.id, usuario_id=usuario.id, caja_id=caja.id if caja else None,
        metodo_pago=metodo, monto=monto,
    ))


def _reembolsar(sesion: Session, venta: Venta, usuario: Usuario, metodo: str | None, monto: Decimal) -> None:
    if monto > 0:
        original = venta.metodo_pago if venta.metodo_pago != "credito" else "efectivo"
        _cobrar(sesion, venta, usuario, metodo or original, -monto)


def _guardar(sesion: Session, venta_id: uuid.UUID) -> Venta:
    sesion.commit()
    sesion.expire_all()
    return repositorio_ventas.obtener(sesion, venta_id)


def _bloquear(sesion: Session, venta_id: uuid.UUID) -> Venta:
    venta = repositorio_ventas.obtener_bloqueada(sesion, venta_id)
    if venta is None:
        raise NoEncontrado("La venta no existe.")
    if venta.estado == "anulado":
        raise Conflicto("La venta ya estaba anulada.")
    return venta


def registrar(sesion: Session, datos: VentaCrear, usuario: Usuario) -> Venta:
    if datos.metodo_pago == "credito" and datos.cliente_id is None:
        raise ErrorNegocio("Para vender al crédito elige el cliente que queda debiendo.", 422)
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
                descuento=Decimal(0),
            )
        )
    if total > TOTAL_MAXIMO:
        raise ErrorNegocio("El total de la venta supera el máximo permitido.", 422)
    _repartir_descuento(sesion, detalles, datos.descuento, usuario)
    total -= datos.descuento

    venta = Venta(
        cliente_id=datos.cliente_id,
        usuario_id=usuario.id,
        metodo_pago=datos.metodo_pago,
        estado="pendiente" if datos.metodo_pago == "credito" and total else "completado",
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
    if datos.metodo_pago != "credito" and total:
        _cobrar(sesion, venta, usuario, datos.metodo_pago, total)
    return _guardar(sesion, venta.id)


def abonar(sesion: Session, venta_id: uuid.UUID, datos: AbonoCrear, usuario: Usuario) -> Venta:
    """Cobra todo o parte de lo que falta pagar de una venta."""
    venta = _bloquear(sesion, venta_id)
    if venta.estado != "pendiente":
        raise Conflicto("Esta venta ya está pagada.")
    saldo = venta.total - pagado(venta)
    if datos.monto > saldo:
        raise ErrorNegocio(f"El monto supera lo que falta pagar (S/ {saldo:.2f}).", 422)
    _cobrar(sesion, venta, usuario, datos.metodo_pago, datos.monto)
    if datos.monto == saldo:
        venta.estado = "completado"
    return _guardar(sesion, venta_id)


def _devolver_lineas(
    sesion: Session, venta: Venta, cantidades: dict[uuid.UUID, int], tipo: str, motivo: str, usuario: Usuario
) -> None:
    """Devuelve unidades al inventario, con los productos bloqueados para no
    pisar ventas simultáneas."""
    detalles = [d for d in venta.detalles if cantidades.get(d.id)]
    productos = repositorio_catalogo.productos_para_venta(sesion, [d.producto_id for d in detalles])
    for detalle in detalles:
        inventario.mover(
            sesion, productos[detalle.producto_id], cantidades[detalle.id], tipo, usuario,
            motivo=f"{motivo} {codigo_venta(venta.id)}", venta_id=venta.id,
        )


def devolver(sesion: Session, venta_id: uuid.UUID, datos: DevolucionCrear, usuario: Usuario) -> Venta:
    """Devolución parcial: baja el total y reembolsa solo lo que se pagó de más."""
    venta = _bloquear(sesion, venta_id)
    cantidades: Counter[uuid.UUID] = Counter()
    for linea in datos.lineas:
        cantidades[linea.detalle_id] += linea.cantidad
    detalles = {detalle.id: detalle for detalle in venta.detalles}
    for detalle_id, cantidad in cantidades.items():
        detalle = detalles.get(detalle_id)
        if detalle is None:
            raise ErrorNegocio("Uno de los productos no pertenece a esta venta.", 422)
        queda = detalle.cantidad - detalle.cantidad_devuelta
        if cantidad > queda:
            raise Conflicto(f"De «{detalle.producto.nombre}» solo se pueden devolver {queda}.")
    if all(d.cantidad_devuelta + cantidades[d.id] == d.cantidad for d in venta.detalles):
        raise ErrorNegocio("Si devuelven todo, usa «Anular venta».", 422)

    _devolver_lineas(sesion, venta, cantidades, "devolucion", "Devolución de", usuario)
    for detalle_id, cantidad in cantidades.items():
        detalle = detalles[detalle_id]
        detalle.cantidad_devuelta += cantidad
        neto = detalle.subtotal - detalle.descuento
        devuelto = _centimos(neto * detalle.cantidad_devuelta / detalle.cantidad)
        venta.total -= devuelto - detalle.monto_devuelto
        detalle.monto_devuelto = devuelto
    cobrado = pagado(venta)
    _reembolsar(sesion, venta, usuario, datos.metodo_pago, cobrado - venta.total)
    if cobrado >= venta.total:
        venta.estado = "completado"
    return _guardar(sesion, venta_id)


def anular(sesion: Session, venta_id: uuid.UUID, usuario: Usuario, metodo: str | None = None) -> Venta:
    """Devuelve al inventario y al cliente todo lo que no se había devuelto ya."""
    venta = _bloquear(sesion, venta_id)
    restantes = {d.id: d.cantidad - d.cantidad_devuelta for d in venta.detalles}
    _devolver_lineas(sesion, venta, restantes, "anulacion", "Anulación de", usuario)
    _reembolsar(sesion, venta, usuario, metodo, pagado(venta))
    venta.estado = "anulado"
    return _guardar(sesion, venta_id)
