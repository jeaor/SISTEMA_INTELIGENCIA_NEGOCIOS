"""Reglas de negocio de clientes y productos."""

import uuid

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from aplicacion.esquemas.clientes import ClienteCrear
from aplicacion.esquemas.productos import CategoriaCrear, MovimientoCrear, ProductoActualizar, ProductoCrear
from aplicacion.modelos import Categoria, Cliente, Producto, Usuario
from aplicacion.repositorios import catalogo as repositorio
from aplicacion.servicios import inventario
from aplicacion.servicios.errores import Conflicto, ErrorNegocio, NoEncontrado

# Datos del producto que pueden quedar vacíos (null explícito los borra).
CAMPOS_OPCIONALES = {"costo", "descripcion", "categoria_id"}


def _cliente_repetido(error: IntegrityError) -> Conflicto:
    """Explica qué dato ya pertenece a otro cliente."""
    restriccion = getattr(getattr(error.orig, "diag", None), "constraint_name", "") or ""
    if "dni" in restriccion:
        return Conflicto("Ya hay un cliente registrado con ese DNI. Búscalo por su DNI.")
    return Conflicto("Ya existe un cliente con ese correo electrónico.")


def crear_cliente(sesion: Session, datos: ClienteCrear) -> Cliente:
    cliente = Cliente(**datos.model_dump())
    sesion.add(cliente)
    try:
        sesion.commit()
    except IntegrityError as error:
        sesion.rollback()
        raise _cliente_repetido(error) from error
    sesion.refresh(cliente)
    return cliente


def actualizar_cliente(sesion: Session, cliente_id: uuid.UUID, datos: ClienteCrear) -> None:
    cliente = repositorio.obtener_cliente(sesion, cliente_id)
    if cliente is None:
        raise NoEncontrado("El cliente no existe.")
    for campo, valor in datos.model_dump().items():
        setattr(cliente, campo, valor)
    try:
        sesion.commit()
    except IntegrityError as error:
        sesion.rollback()
        raise _cliente_repetido(error) from error


def eliminar_cliente(sesion: Session, cliente_id: uuid.UUID) -> None:
    cliente = repositorio.obtener_cliente(sesion, cliente_id)
    if cliente is None:
        raise NoEncontrado("El cliente no existe.")
    if repositorio.cliente_tiene_ventas(sesion, cliente_id):
        raise Conflicto("No se puede eliminar: el cliente tiene ventas registradas.")
    sesion.delete(cliente)
    sesion.commit()


def crear_categoria(sesion: Session, datos: CategoriaCrear) -> Categoria:
    mensaje = f"Ya existe una categoría llamada «{datos.nombre}»."
    if repositorio.existe_categoria(sesion, datos.nombre):
        raise Conflicto(mensaje)
    categoria = Categoria(nombre=datos.nombre)
    sesion.add(categoria)
    try:
        sesion.commit()
    except IntegrityError as error:
        # Otra petición la creó al mismo tiempo (índice único de la tabla).
        sesion.rollback()
        raise Conflicto(mensaje) from error
    sesion.refresh(categoria)
    return categoria


def crear_producto(sesion: Session, datos: ProductoCrear, usuario: Usuario) -> Producto:
    if datos.categoria_id and sesion.get(Categoria, datos.categoria_id) is None:
        raise ErrorNegocio("La categoría seleccionada no existe.", 422)
    # Nace con stock 0 y el stock inicial entra como primer movimiento.
    producto = Producto(**datos.model_dump(exclude={"stock"}), stock=0)
    sesion.add(producto)
    try:
        sesion.flush()
    except IntegrityError as error:
        sesion.rollback()
        raise Conflicto(f"Ya existe un producto con el SKU {datos.sku}.") from error
    if datos.stock:
        inventario.mover(sesion, producto, datos.stock, "inicial", usuario, motivo="Stock inicial")
    sesion.commit()
    sesion.refresh(producto)
    return producto


def actualizar_producto(
    sesion: Session, producto_id: uuid.UUID, datos: ProductoActualizar
) -> Producto:
    producto = sesion.get(Producto, producto_id)
    if producto is None:
        raise NoEncontrado("El producto no existe.")
    if datos.categoria_id and sesion.get(Categoria, datos.categoria_id) is None:
        raise ErrorNegocio("La categoría seleccionada no existe.", 422)
    for campo, valor in datos.model_dump(exclude_unset=True).items():
        if valor is not None or campo in CAMPOS_OPCIONALES:
            setattr(producto, campo, valor)
    sesion.commit()
    sesion.refresh(producto)
    return producto


def registrar_movimiento(
    sesion: Session, producto_id: uuid.UUID, datos: MovimientoCrear, usuario: Usuario
) -> Producto:
    """Entrada, salida o conteo hecho a mano desde Inventario."""
    producto = repositorio.productos_para_venta(sesion, [producto_id]).get(producto_id)
    if producto is None:
        raise NoEncontrado("El producto no existe.")
    diferencia = {
        "entrada": datos.cantidad,
        "salida": -datos.cantidad,
        "conteo": datos.cantidad - producto.stock,
    }[datos.tipo]
    if diferencia == 0:
        raise ErrorNegocio("Este movimiento no cambia el stock.", 422)
    if producto.stock + diferencia < 0:
        raise Conflicto(f"No puedes retirar {datos.cantidad}: solo hay {producto.stock} unidades.")
    inventario.mover(sesion, producto, diferencia, datos.tipo, usuario, motivo=datos.motivo)
    sesion.commit()
    sesion.refresh(producto)
    return producto


def eliminar_producto(sesion: Session, producto_id: uuid.UUID) -> None:
    producto = sesion.get(Producto, producto_id)
    if producto is None:
        raise NoEncontrado("El producto no existe.")
    if repositorio.producto_tiene_ventas(sesion, producto_id):
        raise Conflicto("No se puede eliminar: el producto ya figura en ventas registradas.")
    if repositorio.producto_tiene_compras(sesion, producto_id):
        raise Conflicto("No se puede eliminar: el producto ya figura en compras registradas.")
    sesion.delete(producto)
    sesion.commit()
