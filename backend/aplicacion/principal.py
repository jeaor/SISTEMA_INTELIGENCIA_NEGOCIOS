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

_documentacion = obtener_configuracion().documentacion_api_habilitada

aplicacion = FastAPI(
    title="Sistema de Inteligencia de Negocios",
    description="API REST para pequeñas y medianas empresas.",
    version="0.2.0",
    docs_url="/docs" if _documentacion else None,
    redoc_url="/redoc" if _documentacion else None,
    openapi_url="/openapi.json" if _documentacion else None,
)

# Qué puede cargar y a dónde puede conectarse el navegador en estas páginas:
# - script-src 'self': solo se ejecutan los .js del propio sistema. El código
#   escrito dentro del HTML (onclick="...", <script>...</script>) se bloquea, así
#   que un texto malicioso guardado como nombre de cliente o producto no puede
#   ejecutarse aunque llegara a la página. Los botones usan data-al-pulsar.
# - connect-src e img-src 'self': aunque alguien lograra ejecutar código, no
#   podría enviar la sesión ni los datos a otro servidor.
# - frame-ancestors 'self': otro sitio no puede mostrar el sistema dentro de su
#   página para engañar al usuario (el ticket usa un marco del mismo sitio).
# style-src conserva 'unsafe-inline' porque Tailwind genera los estilos en el
# navegador; al compilarlo a un .css se puede quitar.
POLITICA_CONTENIDO = "; ".join([
    "default-src 'self'",
    "script-src 'self'",
    "style-src 'self' 'unsafe-inline'",
    "img-src 'self' data: blob:",
    "font-src 'self' data:",
    "connect-src 'self'",
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'self'",
    "frame-ancestors 'self'",
])

CABECERAS_SEGURIDAD = {
    "Content-Security-Policy": POLITICA_CONTENIDO,
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "SAMEORIGIN",
    "Referrer-Policy": "same-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=(), payment=()",
    "Cross-Origin-Opener-Policy": "same-origin",
}


@aplicacion.middleware("http")
async def agregar_cabeceras_seguridad(solicitud: Request, siguiente):
    respuesta = await siguiente(solicitud)
    for nombre, valor in CABECERAS_SEGURIDAD.items():
        respuesta.headers.setdefault(nombre, valor)
    if solicitud.url.path.startswith("/api/"):
        # Las respuestas de la API llevan datos del negocio: que no queden
        # guardadas en el navegador ni en servidores intermedios.
        respuesta.headers.setdefault("Cache-Control", "no-store")
    if solicitud.url.scheme == "https":
        respuesta.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    return respuesta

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
