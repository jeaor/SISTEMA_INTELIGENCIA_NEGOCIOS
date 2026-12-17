"""Turnos de caja: cuánto efectivo debería haber y cuánto se contó."""

import uuid
from collections import defaultdict
from collections.abc import Sequence
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from aplicacion.esquemas.caja import CajaCerrar, CajaPublica, MovimientoCajaPublico
from aplicacion.modelos import Caja, MovimientoCaja, PagoVenta, Usuario
from aplicacion.servicios.errores import Conflicto

CERO = Decimal(0)


def abierta(sesion: Session, usuario: Usuario) -> Caja | None:
    """Caja abierta de la persona, bloqueada: nadie la cierra mientras se usa."""
    return sesion.scalar(
        select(Caja)
        .where(Caja.usuario_id == usuario.id, Caja.cerrada_en.is_(None))
        .with_for_update(of=Caja)
        .execution_options(populate_existing=True)
    )


def exigir_abierta(sesion: Session, usuario: Usuario) -> Caja:
    caja = abierta(sesion, usuario)
    if caja is None:
        raise Conflicto("No tienes una caja abierta. Ábrela primero en la página Caja.")
    return caja


def _sumas(sesion: Session, columna, monto, ids: list[uuid.UUID]) -> dict[uuid.UUID, tuple[Decimal, Decimal]]:
    """Por caja: (total que entró, total que salió), ambos positivos."""
    filas = sesion.execute(
        select(
            columna,
            func.coalesce(func.sum(monto).filter(monto > 0), 0),
            func.coalesce(-func.sum(monto).filter(monto < 0), 0),
        ).where(columna.in_(ids)).group_by(columna)
    )
    return defaultdict(lambda: (CERO, CERO), {caja: (entra, sale) for caja, entra, sale in filas})


def a_publicas(sesion: Session, cajas: Sequence[Caja]) -> list[CajaPublica]:
    ids = [caja.id for caja in cajas]
    ventas = _sumas(sesion, PagoVenta.caja_id, PagoVenta.monto, ids)
    otros = _sumas(sesion, MovimientoCaja.caja_id, MovimientoCaja.monto, ids)
    publicas = []
    for caja in cajas:
        cobros, reembolsos = ventas[caja.id]
        ingresos, retiros = otros[caja.id]
        esperado = caja.monto_esperado
        if esperado is None:
            esperado = caja.monto_inicial + cobros - reembolsos + ingresos - retiros
        publicas.append(CajaPublica(
            id=caja.id, usuario=caja.usuario.nombre, abierta_en=caja.abierta_en, cerrada_en=caja.cerrada_en,
            monto_inicial=caja.monto_inicial, cobros=cobros, reembolsos=reembolsos,
            ingresos=ingresos, retiros=retiros, esperado=esperado, contado=caja.monto_contado,
            diferencia=None if caja.monto_contado is None else caja.monto_contado - esperado,
            nota=caja.nota,
        ))
    return publicas


def detalle(sesion: Session, caja: Caja) -> CajaPublica:
    publica = a_publicas(sesion, [caja])[0]
    movimientos = sesion.scalars(
        select(MovimientoCaja).where(MovimientoCaja.caja_id == caja.id).order_by(MovimientoCaja.fecha.desc())
    )
    publica.movimientos = [
        MovimientoCajaPublico(fecha=m.fecha, motivo=m.motivo, monto=m.monto) for m in movimientos
    ]
    return publica


def abrir(sesion: Session, usuario: Usuario, monto_inicial: Decimal) -> CajaPublica:
    caja = Caja(usuario_id=usuario.id, monto_inicial=monto_inicial)
    sesion.add(caja)
    try:
        sesion.commit()
    except IntegrityError as error:
        sesion.rollback()
        raise Conflicto("Ya tienes una caja abierta. Ciérrala antes de abrir otra.") from error
    return detalle(sesion, caja)


def mover(sesion: Session, usuario: Usuario, monto: Decimal, motivo: str) -> MovimientoCaja:
    """Anota efectivo que entra (+) o sale (-). No hace commit."""
    caja = exigir_abierta(sesion, usuario)
    if monto < 0:
        disponible = a_publicas(sesion, [caja])[0].esperado
        if disponible + monto < 0:
            raise Conflicto(f"En la caja solo debería haber S/ {disponible:.2f}.")
    movimiento = MovimientoCaja(caja_id=caja.id, monto=monto, motivo=motivo)
    sesion.add(movimiento)
    sesion.flush()
    return movimiento


def cerrar(sesion: Session, usuario: Usuario, datos: CajaCerrar) -> CajaPublica:
    caja = exigir_abierta(sesion, usuario)
    caja.monto_esperado = a_publicas(sesion, [caja])[0].esperado
    caja.monto_contado = datos.monto_contado
    caja.nota = datos.nota
    caja.cerrada_en = func.now()
    sesion.commit()
    return detalle(sesion, caja)


def listar(sesion: Session, usuario: Usuario, limite: int) -> list[CajaPublica]:
    """El administrador ve las cajas de todos; un vendedor, solo las suyas."""
    consulta = select(Caja).where(Caja.cerrada_en.is_not(None)).order_by(Caja.cerrada_en.desc()).limit(limite)
    if usuario.rol != "admin":
        consulta = consulta.where(Caja.usuario_id == usuario.id)
    return a_publicas(sesion, sesion.scalars(consulta).all())
