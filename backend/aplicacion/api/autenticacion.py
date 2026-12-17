from fastapi import APIRouter, HTTPException, Request, status

from aplicacion.api.dependencias import SesionBD, UsuarioActual
from aplicacion.configuracion.configuracion_general import obtener_configuracion
from aplicacion.esquemas.autenticacion import (
    RespuestaInicioSesion,
    SolicitudCambioContrasena,
    SolicitudInicioSesion,
    SolicitudRegistro,
    UsuarioPublico,
)
from aplicacion.servicios import autenticacion as servicio
from aplicacion.servicios.errores import ErrorNegocio
from aplicacion.utilidades.limite_intentos import (
    LimitadorIntentos,
    fallos_por_cuenta,
    fallos_por_equipo,
    registros_por_equipo,
)

enrutador = APIRouter(prefix="/autenticacion", tags=["Autenticación"])


def _equipo(solicitud: Request) -> str:
    # Dirección IP de quien llama. Detrás de un proxy inverso habría que leer
    # la IP real desde la cabecera que ese proxy agregue.
    return solicitud.client.host if solicitud.client else "desconocido"


def exigir_cupo(*pares: tuple[LimitadorIntentos, str]) -> None:
    """Responde 429 si alguna de las claves superó su límite de intentos."""
    espera = max(limitador.segundos_de_espera(clave) for limitador, clave in pares)
    if espera:
        minutos = max(1, round(espera / 60))
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            f"Demasiados intentos. Espera {minutos} minuto{'s' if minutos != 1 else ''} y vuelve a intentarlo.",
            headers={"Retry-After": str(espera)},
        )


@enrutador.get("/registro")
def estado_registro() -> dict[str, bool]:
    """Indica a la pantalla de login si debe ofrecer «Crear cuenta»."""
    return {"habilitado": obtener_configuracion().registro_publico_habilitado}


@enrutador.post("/registro", status_code=status.HTTP_201_CREATED, response_model=RespuestaInicioSesion)
def registrar(datos: SolicitudRegistro, sesion: SesionBD, solicitud: Request):
    """Crea una cuenta (rol vendedor) y la deja con la sesión iniciada."""
    clave = f"registro:{_equipo(solicitud)}"
    exigir_cupo((registros_por_equipo, clave))
    registros_por_equipo.registrar(clave)
    token, usuario = servicio.registrar_usuario(sesion, datos.nombre, datos.email, datos.contrasena)
    return RespuestaInicioSesion(token=token, usuario=UsuarioPublico.model_validate(usuario))


@enrutador.post("/iniciar-sesion", response_model=RespuestaInicioSesion)
def iniciar_sesion(datos: SolicitudInicioSesion, sesion: SesionBD, solicitud: Request):
    equipo = _equipo(solicitud)
    clave_cuenta = f"login:{equipo}:{datos.email.lower()}"
    clave_equipo = f"login:{equipo}"
    # Se comprueba antes de verificar la contraseña: bloqueado, ni siquiera se prueba.
    exigir_cupo((fallos_por_cuenta, clave_cuenta), (fallos_por_equipo, clave_equipo))
    try:
        token, usuario = servicio.iniciar_sesion(sesion, datos.email, datos.contrasena)
    except ErrorNegocio:
        fallos_por_cuenta.registrar(clave_cuenta)
        fallos_por_equipo.registrar(clave_equipo)
        raise
    fallos_por_cuenta.olvidar(clave_cuenta)
    return RespuestaInicioSesion(token=token, usuario=UsuarioPublico.model_validate(usuario))


@enrutador.get("/yo", response_model=UsuarioPublico)
def usuario_actual(usuario: UsuarioActual):
    return usuario


@enrutador.put("/contrasena", response_model=RespuestaInicioSesion)
def cambiar_contrasena(datos: SolicitudCambioContrasena, sesion: SesionBD, usuario: UsuarioActual):
    # Sin este límite, alguien con una sesión abierta podría adivinar la
    # contraseña actual probando muchas veces en Configuración.
    clave = f"contrasena:{usuario.id}"
    exigir_cupo((fallos_por_cuenta, clave))
    try:
        token = servicio.cambiar_contrasena(sesion, usuario, datos.contrasena_actual, datos.contrasena_nueva)
    except ErrorNegocio:
        fallos_por_cuenta.registrar(clave)
        raise
    fallos_por_cuenta.olvidar(clave)
    return RespuestaInicioSesion(token=token, usuario=UsuarioPublico.model_validate(usuario))
