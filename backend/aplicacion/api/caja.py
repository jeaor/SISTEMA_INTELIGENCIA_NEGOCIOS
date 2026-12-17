from fastapi import APIRouter, Query, status

from aplicacion.api.dependencias import SesionBD, UsuarioActual
from aplicacion.esquemas.caja import CajaAbrir, CajaCerrar, CajaMovimientoCrear, CajaPublica
from aplicacion.servicios import caja as servicio

enrutador = APIRouter(prefix="/caja", tags=["Caja"])


@enrutador.get("", response_model=CajaPublica | None)
def actual(sesion: SesionBD, usuario: UsuarioActual):
    """Caja abierta de quien consulta, o null si no tiene."""
    caja = servicio.abierta(sesion, usuario)
    return servicio.detalle(sesion, caja) if caja else None


@enrutador.get("/historial", response_model=list[CajaPublica])
def historial(sesion: SesionBD, usuario: UsuarioActual, limite: int = Query(default=50, ge=1, le=500)):
    return servicio.listar(sesion, usuario, limite)


@enrutador.post("/abrir", status_code=status.HTTP_201_CREATED, response_model=CajaPublica)
def abrir(datos: CajaAbrir, sesion: SesionBD, usuario: UsuarioActual):
    return servicio.abrir(sesion, usuario, datos.monto_inicial)


@enrutador.post("/movimientos", status_code=status.HTTP_201_CREATED, response_model=CajaPublica)
def mover(datos: CajaMovimientoCrear, sesion: SesionBD, usuario: UsuarioActual):
    servicio.mover(sesion, usuario, datos.monto if datos.tipo == "ingreso" else -datos.monto, datos.motivo)
    sesion.commit()
    return actual(sesion, usuario)


@enrutador.post("/cerrar", response_model=CajaPublica)
def cerrar(datos: CajaCerrar, sesion: SesionBD, usuario: UsuarioActual):
    return servicio.cerrar(sesion, usuario, datos)
