import uuid
from collections.abc import Sequence

from sqlalchemy import exists, select
from sqlalchemy.orm import Session

from aplicacion.modelos import MovimientoStock, Usuario, Venta


def obtener_por_email(sesion: Session, email: str) -> Usuario | None:
    return sesion.scalar(select(Usuario).where(Usuario.email == email.lower()))


def obtener_por_id(sesion: Session, usuario_id: uuid.UUID) -> Usuario | None:
    return sesion.get(Usuario, usuario_id)


def listar(sesion: Session) -> Sequence[Usuario]:
    return sesion.scalars(select(Usuario).order_by(Usuario.created_at)).all()


def tiene_movimientos(sesion: Session, usuario_id: uuid.UUID) -> bool:
    return bool(sesion.scalar(select(exists().where(MovimientoStock.usuario_id == usuario_id))))


def tiene_ventas(sesion: Session, usuario_id: uuid.UUID) -> bool:
    return bool(sesion.scalar(select(exists().where(Venta.usuario_id == usuario_id))))
