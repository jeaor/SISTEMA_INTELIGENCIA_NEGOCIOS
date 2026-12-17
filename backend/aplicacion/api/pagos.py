from fastapi import APIRouter, status

from aplicacion.api.dependencias import SesionBD, UsuarioActual, UsuarioAdministrador
from aplicacion.esquemas.pagos import QrPagoGuardar, QrPagoPublico
from aplicacion.servicios import pagos as servicio

enrutador = APIRouter(prefix="/pagos", tags=["Pagos"])


@enrutador.get("/qr-yape-plin", response_model=QrPagoPublico)
def obtener_qr(sesion: SesionBD, _: UsuarioActual):
    """Cualquier usuario lo consulta para mostrarlo al cobrar."""
    return servicio.obtener(sesion)


@enrutador.put("/qr-yape-plin", response_model=QrPagoPublico)
def guardar_qr(datos: QrPagoGuardar, sesion: SesionBD, administrador: UsuarioAdministrador):
    """Solo el administrador puede subir o reemplazar el QR."""
    return servicio.guardar(sesion, datos, administrador)


@enrutador.delete("/qr-yape-plin", status_code=status.HTTP_204_NO_CONTENT)
def eliminar_qr(sesion: SesionBD, _: UsuarioAdministrador):
    servicio.eliminar(sesion)
