import uuid
from collections.abc import Sequence

from sqlalchemy import String, cast, func, or_, select
from sqlalchemy.orm import Session, selectinload

from aplicacion.modelos import Cliente, Venta


def listar(
    sesion: Session, patron: str | None, estado: str | None, limite: int, desplazamiento: int = 0
) -> Sequence[Venta]:
    consulta = (
        select(Venta)
        .outerjoin(Venta.cliente)
        .options(selectinload(Venta.detalles), selectinload(Venta.pagos))
        .order_by(Venta.fecha.desc(), Venta.id.desc())
        .limit(limite)
        .offset(desplazamiento)
    )
    if patron:
        # El código visible (V-XXXXXXXX) son los últimos 8 caracteres del UUID.
        codigo = func.replace(cast(Venta.id, String), "-", "")
        consulta = consulta.where(or_(Cliente.nombre.ilike(patron), codigo.ilike(patron)))
    if estado:
        consulta = consulta.where(Venta.estado == estado)
    return sesion.scalars(consulta).unique().all()


def obtener_bloqueada(sesion: Session, venta_id: uuid.UUID) -> Venta | None:
    consulta = (
        select(Venta)
        .where(Venta.id == venta_id)
        .options(selectinload(Venta.detalles), selectinload(Venta.pagos))
        .with_for_update(of=Venta)
    )
    return sesion.scalars(consulta).unique().one_or_none()


def obtener(sesion: Session, venta_id: uuid.UUID) -> Venta:
    consulta = select(Venta).where(Venta.id == venta_id).options(selectinload(Venta.detalles), selectinload(Venta.pagos))
    return sesion.scalars(consulta).unique().one()
