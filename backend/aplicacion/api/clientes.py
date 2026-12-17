import uuid

from fastapi import APIRouter, Query, status

from aplicacion.api.dependencias import SesionBD, UsuarioActual, UsuarioAdministrador
from aplicacion.esquemas.clientes import ClienteCrear, ClienteListado, ResumenClientes
from aplicacion.repositorios import estadisticas
from aplicacion.servicios import catalogo as servicio
from aplicacion.utilidades.texto import patron_busqueda

enrutador = APIRouter(prefix="/clientes", tags=["Clientes"])


@enrutador.get("", response_model=list[ClienteListado])
def listar(
    sesion: SesionBD, _: UsuarioActual, buscar: str | None = None,
    limite: int = Query(default=500, ge=1, le=1000),
    desplazamiento: int = Query(default=0, ge=0),
):
    patron = patron_busqueda(buscar) if buscar and buscar.strip() else None
    return estadisticas.listar_clientes(sesion, patron, limite, desplazamiento)


@enrutador.get("/resumen", response_model=ResumenClientes)
def resumen(sesion: SesionBD, _: UsuarioActual):
    return estadisticas.resumen_clientes(sesion)


@enrutador.post("", status_code=status.HTTP_201_CREATED, response_model=ClienteListado)
def crear(datos: ClienteCrear, sesion: SesionBD, _: UsuarioActual):
    cliente = servicio.crear_cliente(sesion, datos)
    return ClienteListado(
        id=cliente.id, nombre=cliente.nombre, email=cliente.email, telefono=cliente.telefono,
        created_at=cliente.created_at, compras=0, ultima_compra=None, total_gastado=0, deuda=0,
    )


@enrutador.put("/{cliente_id}", status_code=status.HTTP_204_NO_CONTENT)
def actualizar(cliente_id: uuid.UUID, datos: ClienteCrear, sesion: SesionBD, _: UsuarioActual):
    """Corrige nombre, correo o teléfono. Igual que al crearlo, lo puede hacer un vendedor."""
    servicio.actualizar_cliente(sesion, cliente_id, datos)


@enrutador.delete("/{cliente_id}", status_code=status.HTTP_204_NO_CONTENT)
def eliminar(cliente_id: uuid.UUID, sesion: SesionBD, _: UsuarioAdministrador):
    """Solo el administrador puede eliminar clientes."""
    servicio.eliminar_cliente(sesion, cliente_id)
