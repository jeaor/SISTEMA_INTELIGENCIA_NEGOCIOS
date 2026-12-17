"""Datos del negocio y avisos de la campana."""

from sqlalchemy import text
from sqlalchemy.orm import Session

from aplicacion.esquemas.negocio import Aviso, NegocioActualizar
from aplicacion.modelos import Negocio, Usuario
from aplicacion.repositorios import estadisticas

DIAS_DEUDA_ANTIGUA = 30


def obtener(sesion: Session) -> Negocio:
    return sesion.get(Negocio, 1)


def actualizar(sesion: Session, datos: NegocioActualizar) -> Negocio:
    negocio = obtener(sesion)
    for campo, valor in datos.model_dump(exclude_unset=True).items():
        setattr(negocio, campo, valor)
    sesion.commit()
    return negocio


def _cantidad(numero: int, singular: str, plural: str) -> str:
    return f"{numero} {singular if numero == 1 else plural}"


def avisos(sesion: Session, usuario: Usuario) -> list[Aviso]:
    lista = []
    stock = estadisticas.resumen_inventario(sesion)
    if stock["agotados"]:
        lista.append(Aviso(
            tipo="agotado", titulo=_cantidad(stock["agotados"], "producto agotado", "productos agotados"),
            detalle="No se pueden vender hasta reponerlos.", pagina="paginas/inventario.html",
        ))
    if stock["stock_bajo"]:
        lista.append(Aviso(
            tipo="stock", titulo=_cantidad(stock["stock_bajo"], "producto con poco stock", "productos con poco stock"),
            detalle="Llegaron a su stock mínimo.", pagina="paginas/inventario.html",
        ))
    deuda = estadisticas.deudas_antiguas(sesion, DIAS_DEUDA_ANTIGUA)
    if deuda["ventas"]:
        lista.append(Aviso(
            tipo="deuda", titulo=_cantidad(deuda["ventas"], "venta sin cobrar", "ventas sin cobrar"),
            detalle=f"Más de {DIAS_DEUDA_ANTIGUA} días de atraso: S/ {deuda['saldo']:,.2f}.",
            pagina="paginas/ventas.html?estado=pendiente",
        ))
    if sesion.scalar(text("""
        SELECT EXISTS (SELECT 1 FROM cajas WHERE usuario_id = :usuario AND cerrada_en IS NULL
                                             AND abierta_en < date_trunc('day', now()))
    """), {"usuario": usuario.id}):
        lista.append(Aviso(
            tipo="caja", titulo="Tu caja sigue abierta desde otro día",
            detalle="Cuenta el efectivo y ciérrala.", pagina="paginas/caja.html",
        ))
    return lista
