"""Proveedores, compras y gastos: solo para el administrador, porque muestran costos."""

import uuid

from fastapi import APIRouter, Depends, Query, status

from aplicacion.api.dependencias import SesionBD, UsuarioAdministrador, requerir_administrador
from aplicacion.esquemas.compras import (
    CompraCrear,
    CompraPublica,
    GastoCrear,
    GastoPublico,
    ProveedorDatos,
    ProveedorPublico,
)
from aplicacion.servicios import compras as servicio

enrutador = APIRouter(tags=["Compras y gastos"], dependencies=[Depends(requerir_administrador)])


@enrutador.get("/proveedores", response_model=list[ProveedorPublico])
def listar_proveedores(sesion: SesionBD):
    return servicio.listar_proveedores(sesion)


@enrutador.post("/proveedores", status_code=status.HTTP_201_CREATED, response_model=ProveedorPublico)
def crear_proveedor(datos: ProveedorDatos, sesion: SesionBD):
    return servicio.guardar_proveedor(sesion, datos)


@enrutador.put("/proveedores/{proveedor_id}", response_model=ProveedorPublico)
def actualizar_proveedor(proveedor_id: uuid.UUID, datos: ProveedorDatos, sesion: SesionBD):
    return servicio.guardar_proveedor(sesion, datos, proveedor_id)


@enrutador.delete("/proveedores/{proveedor_id}", status_code=status.HTTP_204_NO_CONTENT)
def eliminar_proveedor(proveedor_id: uuid.UUID, sesion: SesionBD):
    servicio.eliminar_proveedor(sesion, proveedor_id)


@enrutador.get("/compras", response_model=list[CompraPublica])
def listar_compras(
    sesion: SesionBD, limite: int = Query(default=200, ge=1, le=1000), desplazamiento: int = Query(default=0, ge=0)
):
    return servicio.listar_compras(sesion, limite, desplazamiento)


@enrutador.post("/compras", status_code=status.HTTP_201_CREATED, response_model=CompraPublica)
def registrar_compra(datos: CompraCrear, sesion: SesionBD, administrador: UsuarioAdministrador):
    return servicio.registrar_compra(sesion, datos, administrador)


@enrutador.delete("/compras/{compra_id}", status_code=status.HTTP_204_NO_CONTENT)
def eliminar_compra(compra_id: uuid.UUID, sesion: SesionBD, administrador: UsuarioAdministrador):
    servicio.eliminar_compra(sesion, compra_id, administrador)


@enrutador.get("/gastos", response_model=list[GastoPublico])
def listar_gastos(
    sesion: SesionBD, limite: int = Query(default=200, ge=1, le=1000), desplazamiento: int = Query(default=0, ge=0)
):
    return servicio.listar_gastos(sesion, limite, desplazamiento)


@enrutador.post("/gastos", status_code=status.HTTP_201_CREATED, response_model=GastoPublico)
def registrar_gasto(datos: GastoCrear, sesion: SesionBD, administrador: UsuarioAdministrador):
    return servicio.registrar_gasto(sesion, datos, administrador)


@enrutador.delete("/gastos/{gasto_id}", status_code=status.HTTP_204_NO_CONTENT)
def eliminar_gasto(gasto_id: uuid.UUID, sesion: SesionBD):
    servicio.eliminar_gasto(sesion, gasto_id)
