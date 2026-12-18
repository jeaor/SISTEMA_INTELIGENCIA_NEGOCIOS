import uuid
from collections.abc import Sequence
from datetime import date, timedelta

from sqlalchemy import String, cast, func, or_, select
from sqlalchemy.orm import Session, selectinload

from aplicacion.modelos import Cliente, Venta


def listar(
    sesion: Session, patron: str | None, estado: str | None, limite: int, desplazamiento: int = 0,
    desde: date | None = None, hasta: date | None = None,
) -> Sequence[Venta]:
    """desde y hasta son días locales, ambos incluidos (la conexión usa la zona
    horaria del negocio, así que un date se compara con la medianoche local)."""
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
        consulta = consulta.where(or_(
            Cliente.nombre.ilike(patron), Cliente.dni.ilike(patron), Cliente.telefono.ilike(patron),
            codigo.ilike(patron),
        ))
    if estado:
        consulta = consulta.where(Venta.estado == estado)
    if desde:
        consulta = consulta.where(Venta.fecha >= desde)
    if hasta:
        consulta = consulta.where(Venta.fecha < hasta + timedelta(days=1))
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
