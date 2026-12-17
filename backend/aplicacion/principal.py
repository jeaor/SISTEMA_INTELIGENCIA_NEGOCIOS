import logging
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.exc import DBAPIError, OperationalError

from aplicacion.api import enrutador_api
from aplicacion.configuracion.configuracion_general import obtener_configuracion
from aplicacion.servicios.errores import ErrorNegocio

registro = logging.getLogger(__name__)

DIRECTORIO_FRONTEND = Path(__file__).resolve().parents[2] / "frontend"

aplicacion = FastAPI(
    title="Sistema de Inteligencia de Negocios",
    description="API REST para pequeñas y medianas empresas.",
    version="0.2.0",
)

aplicacion.add_middleware(
    CORSMiddleware,
    allow_origins=obtener_configuracion().origenes_permitidos,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
    expose_headers=["Content-Disposition"],
)


@aplicacion.exception_handler(ErrorNegocio)
def manejar_error_negocio(_: Request, error: ErrorNegocio) -> JSONResponse:
    return JSONResponse({"detail": error.mensaje}, status_code=error.codigo_http)


@aplicacion.exception_handler(OperationalError)
def manejar_base_datos_caida(_: Request, error: OperationalError) -> JSONResponse:
    # El frontend muestra "No hay conexión a la Base de Datos" ante un 503.
    registro.error("PostgreSQL no disponible: %s", error.orig)
    return JSONResponse({"detail": "No hay conexión a la Base de Datos."}, status_code=503)


@aplicacion.exception_handler(DBAPIError)
def manejar_error_base_datos(_: Request, error: DBAPIError) -> JSONResponse:
    registro.exception("Error de base de datos", exc_info=error)
    return JSONResponse({"detail": "Error al procesar la operación en la base de datos."}, 500)


aplicacion.include_router(enrutador_api)

# El backend también sirve el frontend: http://127.0.0.1:8000/ abre el sistema
# con el mismo origen que la API, sin problemas de CORS. Se monta al final para
# que no tape las rutas /api, /docs y /redoc.
class FrontendSinCache(StaticFiles):
    """Obliga al navegador a revalidar cada archivo (responde 304 si no cambió).
    Sin esto, el navegador puede seguir usando un .js viejo tras actualizar el
    frontend y los botones nuevos dejan de funcionar."""

    def file_response(self, *args, **kwargs):
        respuesta = super().file_response(*args, **kwargs)
        respuesta.headers["Cache-Control"] = "no-cache"
        return respuesta


if DIRECTORIO_FRONTEND.is_dir():
    aplicacion.mount("/", FrontendSinCache(directory=DIRECTORIO_FRONTEND, html=True), name="frontend")
