from fastapi import APIRouter
from sqlalchemy import text

from aplicacion.api import (
    analisis,
    autenticacion,
    caja,
    clientes,
    compras,
    negocio,
    pagos,
    productos,
    respaldo,
    usuarios,
    ventas,
)
from aplicacion.api.dependencias import SesionBD

enrutador_api = APIRouter(prefix="/api")


@enrutador_api.get("/salud", tags=["Sistema"])
def salud(sesion: SesionBD):
    """Responde 200 si la API y PostgreSQL están operativos."""
    sesion.execute(text("SELECT 1"))
    return {"api": "ok", "base_datos": "ok"}


for modulo in (
    autenticacion, clientes, productos, ventas, caja, compras, analisis, negocio, pagos, usuarios, respaldo,
):
    enrutador_api.include_router(modulo.enrutador)
