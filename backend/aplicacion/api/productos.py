import uuid

from fastapi import APIRouter, HTTPException, Query, status

from aplicacion.api.dependencias import SesionBD, UsuarioActual, UsuarioAdministrador
from aplicacion.esquemas.productos import (
    CategoriaCrear,
    CategoriaPublica,
    MovimientoCrear,
    MovimientoPublico,
    ProductoActualizar,
    ProductoCrear,
    ProductoPublico,
    ResumenInventario,
)
from aplicacion.modelos import Producto, Usuario
from aplicacion.repositorios import catalogo as repositorio
from aplicacion.repositorios import estadisticas
from aplicacion.servicios import catalogo as servicio
from aplicacion.utilidades.texto import patron_busqueda

enrutador = APIRouter(tags=["Inventario"])


def _publico(producto: Producto, usuario: Usuario) -> ProductoPublico:
    """El costo revela la ganancia del negocio: solo lo recibe el administrador."""
    publico = ProductoPublico.model_validate(producto)
    if usuario.rol != "admin":
        publico.costo = None
    return publico


@enrutador.get("/categorias", response_model=list[CategoriaPublica])
def listar_categorias(sesion: SesionBD, _: UsuarioActual):
    return repositorio.listar_categorias(sesion)


@enrutador.post("/categorias", status_code=status.HTTP_201_CREATED, response_model=CategoriaPublica)
def crear_categoria(datos: CategoriaCrear, sesion: SesionBD, _: UsuarioActual):
    return servicio.crear_categoria(sesion, datos)


@enrutador.get("/productos", response_model=list[ProductoPublico])
def listar(
    sesion: SesionBD, usuario: UsuarioActual,
    buscar: str | None = None, categoria_id: uuid.UUID | None = None,
    limite: int = Query(default=1000, ge=1, le=1000),
    desplazamiento: int = Query(default=0, ge=0),
):
    patron = patron_busqueda(buscar) if buscar and buscar.strip() else None
    productos = repositorio.listar_productos(sesion, patron, categoria_id, limite, desplazamiento)
    return [_publico(p, usuario) for p in productos]


@enrutador.get("/productos/resumen", response_model=ResumenInventario)
def resumen(sesion: SesionBD, _: UsuarioActual):
    return estadisticas.resumen_inventario(sesion)


@enrutador.post("/productos", status_code=status.HTTP_201_CREATED, response_model=ProductoPublico)
def crear(datos: ProductoCrear, sesion: SesionBD, usuario: UsuarioActual):
    if usuario.rol != "admin" and datos.costo is not None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Solo el administrador puede registrar el costo.")
    return _publico(servicio.crear_producto(sesion, datos, usuario), usuario)


@enrutador.patch("/productos/{producto_id}", response_model=ProductoPublico)
def actualizar(producto_id: uuid.UUID, datos: ProductoActualizar, sesion: SesionBD, administrador: UsuarioAdministrador):
    """Corrige los datos del producto: solo el administrador."""
    return _publico(servicio.actualizar_producto(sesion, producto_id, datos), administrador)


@enrutador.get("/productos/{producto_id}/movimientos", response_model=list[MovimientoPublico])
def listar_movimientos(
    producto_id: uuid.UUID, sesion: SesionBD, _: UsuarioActual,
    limite: int = Query(default=100, ge=1, le=500),
):
    return [
        MovimientoPublico(
            fecha=m.fecha, tipo=m.tipo, cantidad=m.cantidad, stock_resultante=m.stock_resultante,
            motivo=m.motivo, usuario=m.usuario.nombre if m.usuario else None,
        )
        for m in repositorio.listar_movimientos(sesion, producto_id, limite)
    ]


@enrutador.post(
    "/productos/{producto_id}/movimientos", status_code=status.HTTP_201_CREATED, response_model=ProductoPublico
)
def registrar_movimiento(producto_id: uuid.UUID, datos: MovimientoCrear, sesion: SesionBD, usuario: UsuarioActual):
    """Cualquier usuario ajusta el stock, pero siempre con un motivo y a su nombre."""
    return _publico(servicio.registrar_movimiento(sesion, producto_id, datos, usuario), usuario)


@enrutador.delete("/productos/{producto_id}", status_code=status.HTTP_204_NO_CONTENT)
def eliminar(producto_id: uuid.UUID, sesion: SesionBD, _: UsuarioAdministrador):
    """Solo el administrador puede eliminar productos."""
    servicio.eliminar_producto(sesion, producto_id)
