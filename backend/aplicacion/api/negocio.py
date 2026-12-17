from fastapi import APIRouter

from aplicacion.api.dependencias import SesionBD, UsuarioActual, UsuarioAdministrador
from aplicacion.esquemas.negocio import Aviso, NegocioActualizar, NegocioPublico
from aplicacion.servicios import negocio as servicio

enrutador = APIRouter(tags=["Negocio"])


@enrutador.get("/negocio", response_model=NegocioPublico)
def obtener(sesion: SesionBD, _: UsuarioActual):
    return servicio.obtener(sesion)


@enrutador.patch("/negocio", response_model=NegocioPublico)
def actualizar(datos: NegocioActualizar, sesion: SesionBD, _: UsuarioAdministrador):
    return servicio.actualizar(sesion, datos)


@enrutador.get("/avisos", response_model=list[Aviso])
def avisos(sesion: SesionBD, usuario: UsuarioActual):
    return servicio.avisos(sesion, usuario)
