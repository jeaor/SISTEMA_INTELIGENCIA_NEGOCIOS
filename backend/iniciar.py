import subprocess
import sys
from pathlib import Path

DIRECTORIO_BACKEND = Path(__file__).resolve().parent
PYTHON_ENTORNO = DIRECTORIO_BACKEND / ".venv" / "Scripts" / "python.exe"


def _usar_entorno_virtual() -> None:
    """Si se ejecutó con un Python ajeno al proyecto (sin activar .venv), vuelve
    a lanzar este archivo con el Python del entorno virtual, que es donde están
    instalados uvicorn, FastAPI y las demás dependencias."""
    if sys.prefix != sys.base_prefix:
        return  # Ya se está ejecutando dentro de un entorno virtual.
    if not PYTHON_ENTORNO.is_file():
        sys.exit(
            "No se encontró el entorno virtual en backend/.venv.\n"
            "Créelo e instale las dependencias:\n"
            "  py -3.13 -m venv .venv\n"
            "  .venv\\Scripts\\python -m pip install -r requisitos.txt"
        )
    resultado = subprocess.run([str(PYTHON_ENTORNO), __file__, *sys.argv[1:]])
    sys.exit(resultado.returncode)


if __name__ == "__main__":
    _usar_entorno_virtual()

try:
    import uvicorn
except ModuleNotFoundError:
    sys.exit(
        "uvicorn no está instalado en este entorno. Ejecute desde backend:\n"
        "  python -m pip install -r requisitos.txt"
    )

from aplicacion.configuracion.configuracion_general import obtener_configuracion


def iniciar_servidor() -> None:
    configuracion = obtener_configuracion()

    uvicorn.run(
        "aplicacion.principal:aplicacion",
        app_dir=str(DIRECTORIO_BACKEND),
        host=configuracion.servidor_direccion,
        port=configuracion.servidor_puerto,
        reload=configuracion.servidor_recarga_automatica,
        reload_dirs=[str(DIRECTORIO_BACKEND / "aplicacion")],
        # No anunciar qué servidor y versión se usan (cabecera "server: uvicorn").
        server_header=False,
    )


if __name__ == "__main__":
    iniciar_servidor()
