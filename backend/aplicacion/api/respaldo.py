from datetime import datetime
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Response

from aplicacion.api.autenticacion import exigir_cupo
from aplicacion.api.dependencias import UsuarioAdministrador
from aplicacion.configuracion.configuracion_general import obtener_configuracion
from aplicacion.esquemas.autenticacion import SolicitudRespaldo
from aplicacion.servicios import respaldo as servicio
from aplicacion.servicios.errores import ErrorNegocio
from aplicacion.utilidades.limite_intentos import fallos_por_cuenta

enrutador = APIRouter(prefix="/respaldo", tags=["Respaldo"])


@enrutador.post("", response_class=Response)
def descargar(datos: SolicitudRespaldo, administrador: UsuarioAdministrador):
    """Copia completa de la base de datos. Solo el administrador, con su contraseña."""
    # Misma clave que el cambio de contraseña: los intentos se suman.
    clave = f"contrasena:{administrador.id}"
    exigir_cupo((fallos_por_cuenta, clave))
    try:
        contenido = servicio.generar(administrador, datos.contrasena)
    except ErrorNegocio as error:
        if error.codigo_http == 400:
            fallos_por_cuenta.registrar(clave)
        raise
    fallos_por_cuenta.olvidar(clave)
    ahora = datetime.now(ZoneInfo(obtener_configuracion().zona_horaria))
    return Response(
        contenido,
        media_type="application/octet-stream",
        headers={
            "Content-Disposition": f'attachment; filename="respaldo_{ahora:%Y-%m-%d_%H%M}.dump"',
            "Cache-Control": "no-store",
        },
    )
