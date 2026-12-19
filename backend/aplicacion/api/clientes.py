import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Path, Query, status

from aplicacion.api.dependencias import SesionBD, UsuarioActual, UsuarioAdministrador
from aplicacion.esquemas.clientes import ClienteCrear, ClienteListado, ConsultaDni, ResumenClientes
from aplicacion.repositorios import estadisticas
from aplicacion.servicios import catalogo as servicio
from aplicacion.servicios import consulta_dni
from aplicacion.utilidades.limite_intentos import consultas_dni_por_usuario
from aplicacion.utilidades.texto import patron_busqueda

enrutador = APIRouter(prefix="/clientes", tags=["Clientes"])


@enrutador.get("", response_model=list[ClienteListado])
def listar(
    sesion: SesionBD, _: UsuarioActual, buscar: str | None = None,
    dni: str | None = Query(default=None, pattern=r"^\d{8}$", description="DNI exacto"),
    celular: str | None = Query(default=None, pattern=r"^\+?[\d\s-]{6,20}$", description="Celular exacto"),
    desde: date | None = Query(default=None, description="Compraron desde este día"),
    hasta: date | None = Query(default=None, description="Compraron hasta este día"),
    limite: int = Query(default=500, ge=1, le=1000),
    desplazamiento: int = Query(default=0, ge=0),
):
    patron = patron_busqueda(buscar) if buscar and buscar.strip() else None
    solo_digitos = "".join(c for c in celular if c.isdigit()) if celular else None
    return estadisticas.listar_clientes(
        sesion, patron, limite, desplazamiento, dni=dni, celular=solo_digitos, desde=desde, hasta=hasta,
    )


@enrutador.get("/resumen", response_model=ResumenClientes)
def resumen(sesion: SesionBD, _: UsuarioActual):
    return estadisticas.resumen_clientes(sesion)


@enrutador.get("/consulta-dni/{dni}", response_model=ConsultaDni)
def consultar_dni(dni: Annotated[str, Path(pattern=r"^[0-9]{8}$")], usuario: UsuarioActual):
    """Nombre de un cliente nuevo según un servicio externo. No guarda nada."""
    if consulta_dni.esta_configurada():
        clave = str(usuario.id)
        if consultas_dni_por_usuario.segundos_de_espera(clave):
            return ConsultaDni(estado="no_disponible")
        consultas_dni_por_usuario.registrar(clave)
    return consulta_dni.consultar(dni)


@enrutador.post("", status_code=status.HTTP_201_CREATED, response_model=ClienteListado)
def crear(datos: ClienteCrear, sesion: SesionBD, _: UsuarioActual):
    """Registra al cliente que está comprando (desde Ventas)."""
    cliente = servicio.crear_cliente(sesion, datos)
    return ClienteListado(
        id=cliente.id, nombre=cliente.nombre, dni=cliente.dni, email=cliente.email, telefono=cliente.telefono,
        created_at=cliente.created_at, compras=0, ultima_compra=None, total_gastado=0, deuda=0,
    )


@enrutador.put("/{cliente_id}", status_code=status.HTTP_204_NO_CONTENT)
def actualizar(cliente_id: uuid.UUID, datos: ClienteCrear, sesion: SesionBD, _: UsuarioActual):
    """Corrige nombre, DNI, correo o teléfono. Igual que al crearlo, lo puede hacer un vendedor."""
    servicio.actualizar_cliente(sesion, cliente_id, datos)


@enrutador.delete("/{cliente_id}", status_code=status.HTTP_204_NO_CONTENT)
def eliminar(cliente_id: uuid.UUID, sesion: SesionBD, _: UsuarioAdministrador):
    """Solo el administrador puede eliminar clientes."""
    servicio.eliminar_cliente(sesion, cliente_id)
