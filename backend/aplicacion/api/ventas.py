import uuid

from fastapi import APIRouter, Query, status

from aplicacion.api.dependencias import SesionBD, UsuarioActual, UsuarioAdministrador
from aplicacion.esquemas.ventas import (
    AbonoCrear,
    DevolucionCrear,
    EstadoVenta,
    Reembolso,
    ResumenVentas,
    VentaCrear,
    VentaPublica,
)
from aplicacion.repositorios import estadisticas
from aplicacion.repositorios import ventas as repositorio
from aplicacion.servicios import ventas as servicio
from aplicacion.utilidades.texto import patron_busqueda

enrutador = APIRouter(prefix="/ventas", tags=["Ventas"])


@enrutador.get("", response_model=list[VentaPublica])
def listar(
    sesion: SesionBD, _: UsuarioActual,
    buscar: str | None = None,
    estado: EstadoVenta | None = None,
    limite: int = Query(default=200, ge=1, le=2000),
    desplazamiento: int = Query(default=0, ge=0),
):
    patron = None
    if buscar and buscar.strip():
        texto = buscar.strip()
        if texto.upper().startswith("V-"):
            texto = texto[2:]
        patron = patron_busqueda(texto)
    return [servicio.a_publica(v) for v in repositorio.listar(sesion, patron, estado, limite, desplazamiento)]


@enrutador.get("/resumen", response_model=ResumenVentas)
def resumen(sesion: SesionBD, _: UsuarioActual):
    datos = dict(estadisticas.resumen_ventas(sesion))
    datos["flujo_diario"] = estadisticas.serie_ingresos(sesion, "day", 30)
    return datos


@enrutador.post("", status_code=status.HTTP_201_CREATED, response_model=VentaPublica)
def registrar(datos: VentaCrear, sesion: SesionBD, usuario: UsuarioActual):
    return servicio.a_publica(servicio.registrar(sesion, datos, usuario))


@enrutador.post("/{venta_id}/pagos", response_model=VentaPublica)
def abonar(venta_id: uuid.UUID, datos: AbonoCrear, sesion: SesionBD, usuario: UsuarioActual):
    return servicio.a_publica(servicio.abonar(sesion, venta_id, datos, usuario))


@enrutador.post("/{venta_id}/devoluciones", response_model=VentaPublica)
def devolver(venta_id: uuid.UUID, datos: DevolucionCrear, sesion: SesionBD, administrador: UsuarioAdministrador):
    """Solo el administrador puede registrar devoluciones."""
    return servicio.a_publica(servicio.devolver(sesion, venta_id, datos, administrador))


@enrutador.post("/{venta_id}/anular", response_model=VentaPublica)
def anular(
    venta_id: uuid.UUID, sesion: SesionBD, administrador: UsuarioAdministrador, datos: Reembolso | None = None
):
    """Solo el administrador puede anular ventas."""
    return servicio.a_publica(servicio.anular(sesion, venta_id, administrador, datos.metodo_pago if datos else None))
