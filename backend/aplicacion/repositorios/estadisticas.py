"""Consultas analíticas. Se escriben en SQL porque así se leen mejor que con el ORM.

La conexión usa la zona horaria del negocio (ver configuracion/base_datos.py),
de modo que now() y date_trunc() trabajan con días y meses locales. Las ventas
anuladas nunca cuentan como ingreso.
"""

from datetime import date

from sqlalchemy import RowMapping, text
from sqlalchemy.orm import Session

VENTA_VALIDA = "v.estado <> 'anulado'"

# Lo que realmente se vendió de cada línea: sin descuentos ni devoluciones.
IMPORTE = "(d.subtotal - d.descuento - d.monto_devuelto)"
UNIDADES = "(d.cantidad - d.cantidad_devuelta)"

# Lo que falta cobrar de cada venta pendiente.
SALDOS = """
    SELECT v.id, v.cliente_id, v.fecha,
           v.total - coalesce((SELECT sum(p.monto) FROM pagos_venta p WHERE p.venta_id = v.id), 0) AS saldo
    FROM ventas v WHERE v.estado = 'pendiente'
"""

# periodo -> (unidad de date_trunc, cantidad de puntos de la serie)
VENTANAS = {"diario": ("day", 30), "semanal": ("week", 12), "mensual": ("month", 12)}


def resumen_anual(sesion: Session) -> RowMapping:
    return sesion.execute(text(f"""
        SELECT
            extract(year FROM now())::int                                    AS anio,
            coalesce(sum(v.total) FILTER (WHERE v.fecha >= date_trunc('year', now())), 0)
                                                                             AS ingresos_anio,
            count(*) FILTER (WHERE v.fecha >= date_trunc('year', now()))     AS pedidos_anio,
            coalesce(sum(v.total) FILTER (WHERE v.fecha >= date_trunc('month', now())), 0)
                                                                             AS ventas_mes,
            (SELECT count(*) FROM clientes c
              WHERE c.created_at >= date_trunc('month', now()))              AS clientes_nuevos_mes
        FROM ventas v
        WHERE {VENTA_VALIDA}
    """)).mappings().one()


def tendencia_mensual(sesion: Session) -> list[RowMapping]:
    """Ingresos de cada mes del año actual frente al mismo mes del año anterior."""
    return list(sesion.execute(text(f"""
        SELECT m.mes,
               coalesce(sum(v.total) FILTER (
                   WHERE v.fecha >= date_trunc('year', now())), 0)           AS actual,
               coalesce(sum(v.total) FILTER (
                   WHERE v.fecha <  date_trunc('year', now())), 0)           AS anterior
        FROM generate_series(1, 12) AS m(mes)
        LEFT JOIN ventas v
               ON extract(month FROM v.fecha) = m.mes
              AND v.fecha >= date_trunc('year', now()) - interval '1 year'
              AND {VENTA_VALIDA}
        GROUP BY m.mes
        ORDER BY m.mes
    """)).mappings())


def totales_por_metodo_pago(sesion: Session) -> list[RowMapping]:
    return list(sesion.execute(text(f"""
        SELECT v.metodo_pago, sum(v.total) AS total, count(*) AS cantidad
        FROM ventas v
        WHERE {VENTA_VALIDA} AND v.fecha >= date_trunc('year', now())
        GROUP BY v.metodo_pago
        ORDER BY total DESC
    """)).mappings())


def resumen_ventas(sesion: Session) -> RowMapping:
    return sesion.execute(text(f"""
        SELECT
            coalesce(sum(v.total) FILTER (WHERE v.fecha >= date_trunc('day', now())), 0)
                                                                    AS ventas_hoy,
            coalesce(sum(v.total), 0)                               AS ventas_mes,
            count(*)                                                AS transacciones_mes,
            mode() WITHIN GROUP (ORDER BY v.metodo_pago)            AS metodo_mas_usado,
            (SELECT coalesce(sum(saldo), 0) FROM ({SALDOS}) s)      AS por_cobrar
        FROM ventas v
        WHERE {VENTA_VALIDA} AND v.fecha >= date_trunc('month', now())
    """)).mappings().one()


def serie_ingresos(sesion: Session, unidad: str, puntos: int) -> list[RowMapping]:
    """Ingresos agrupados por día, semana o mes, incluyendo los periodos en cero."""
    if unidad not in {"day", "week", "month"}:
        raise ValueError(unidad)
    return list(sesion.execute(text(f"""
        WITH periodos AS (
            SELECT generate_series(
                date_trunc('{unidad}', now()) - (:puntos - 1) * interval '1 {unidad}',
                date_trunc('{unidad}', now()),
                interval '1 {unidad}'
            ) AS inicio
        )
        SELECT to_char(p.inicio, 'YYYY-MM-DD') AS etiqueta,
               coalesce(sum(v.total), 0)       AS total
        FROM periodos p
        LEFT JOIN ventas v
               ON date_trunc('{unidad}', v.fecha) = p.inicio
              AND {VENTA_VALIDA}
        GROUP BY p.inicio
        ORDER BY p.inicio
    """), {"puntos": puntos}).mappings())


def resumen_periodo(sesion: Session, unidad: str, puntos: int) -> RowMapping:
    return sesion.execute(text(f"""
        WITH ventas_periodo AS (
            SELECT v.id, v.total FROM ventas v
            WHERE {VENTA_VALIDA}
              AND v.fecha >= date_trunc('{unidad}', now()) - (:puntos - 1) * interval '1 {unidad}'
        )
        SELECT coalesce(sum(total), 0) AS ventas_periodo,
               count(*)                AS transacciones,
               coalesce((SELECT sum({UNIDADES}) FROM detalle_ventas d
                          WHERE d.venta_id IN (SELECT id FROM ventas_periodo)), 0)
                                       AS unidades_vendidas
        FROM ventas_periodo
    """), {"puntos": puntos}).mappings().one()


def ganancia_periodo(sesion: Session, unidad: str, puntos: int) -> list[RowMapping]:
    """Ganancia bruta por día, semana o mes: ingresos menos costo de lo vendido.

    Las líneas sin costo registrado no entran en la ganancia (sum ignora los
    NULL); se informan aparte para no presentar una cifra engañosa.
    """
    return list(sesion.execute(text(f"""
        SELECT to_char(date_trunc('{unidad}', v.fecha), 'YYYY-MM-DD')          AS etiqueta,
               sum({IMPORTE} - {UNIDADES} * d.costo_unitario)                 AS ganancia,
               coalesce(sum({IMPORTE}) FILTER (WHERE d.costo_unitario IS NOT NULL), 0) AS con_costo,
               coalesce(sum({IMPORTE}) FILTER (WHERE d.costo_unitario IS NULL), 0)     AS sin_costo
        FROM detalle_ventas d
        JOIN ventas v ON v.id = d.venta_id
        WHERE {VENTA_VALIDA}
          AND v.fecha >= date_trunc('{unidad}', now()) - (:puntos - 1) * interval '1 {unidad}'
        GROUP BY 1
    """), {"puntos": puntos}).mappings())


def ranking_productos(sesion: Session, unidad: str, puntos: int, limite: int = 10) -> list[RowMapping]:
    return list(sesion.execute(text(f"""
        SELECT p.nombre AS producto, c.nombre AS categoria,
               sum({UNIDADES}) AS unidades, sum({IMPORTE}) AS ingresos,
               sum({IMPORTE} - {UNIDADES} * d.costo_unitario) AS ganancia
        FROM detalle_ventas d
        JOIN ventas v     ON v.id = d.venta_id
        JOIN productos p  ON p.id = d.producto_id
        LEFT JOIN categorias c ON c.id = p.categoria_id
        WHERE {VENTA_VALIDA}
          AND v.fecha >= date_trunc('{unidad}', now()) - (:puntos - 1) * interval '1 {unidad}'
        GROUP BY p.id, p.nombre, c.nombre
        ORDER BY unidades DESC, ingresos DESC
        LIMIT :limite
    """), {"puntos": puntos, "limite": limite}).mappings())


# Solo los dígitos del celular, sin espacios, guiones ni el +51 del inicio.
CELULAR = "right(regexp_replace(coalesce(c.telefono, ''), '[^0-9]', '', 'g'), 9)"


def listar_clientes(
    sesion: Session, patron: str | None, limite: int, desplazamiento: int, *,
    dni: str | None = None, celular: str | None = None,
    desde: date | None = None, hasta: date | None = None,
) -> list[RowMapping]:
    """Clientes con su historial. dni y celular buscan exacto (Ventas los usa
    para reconocer al cliente que está comprando); desde y hasta dejan solo a
    quienes compraron en esas fechas (incluidas)."""
    condiciones = []
    if patron:
        condiciones.append("""(c.nombre ILIKE :patron OR c.email ILIKE :patron
                       OR c.telefono ILIKE :patron OR c.dni ILIKE :patron)""")
    if dni:
        condiciones.append("c.dni = :dni")
    if celular:
        condiciones.append(f"{CELULAR} = right(:celular, 9)")
    if desde or hasta:
        condiciones.append(f"""EXISTS (
            SELECT 1 FROM ventas v WHERE v.cliente_id = c.id AND {VENTA_VALIDA}
              AND (CAST(:desde AS date) IS NULL OR v.fecha >= CAST(:desde AS date))
              AND (CAST(:hasta AS date) IS NULL OR v.fecha < CAST(:hasta AS date) + 1))""")
    filtro = f"WHERE {' AND '.join(condiciones)}" if condiciones else ""
    parametros = {
        "patron": patron, "dni": dni, "celular": celular, "desde": desde, "hasta": hasta,
        "limite": limite, "desplazamiento": desplazamiento,
    }
    return list(sesion.execute(text(f"""
        SELECT c.id, c.nombre, c.dni, c.email, c.telefono, c.created_at,
               count(v.id)                AS compras,
               max(v.fecha)               AS ultima_compra,
               coalesce(sum(v.total), 0)  AS total_gastado,
               coalesce((SELECT sum(s.saldo) FROM ({SALDOS}) s WHERE s.cliente_id = c.id), 0) AS deuda
        FROM clientes c
        LEFT JOIN ventas v ON v.cliente_id = c.id AND {VENTA_VALIDA}
        {filtro}
        GROUP BY c.id
        ORDER BY c.nombre, c.id
        LIMIT :limite OFFSET :desplazamiento
    """), parametros).mappings())


def resumen_clientes(sesion: Session) -> RowMapping:
    return sesion.execute(text(f"""
        SELECT
            (SELECT count(*) FROM clientes)                                     AS total_clientes,
            (SELECT count(*) FROM clientes
              WHERE created_at >= date_trunc('month', now()))                    AS nuevos_mes,
            (SELECT count(*) FROM (
                 SELECT v.cliente_id FROM ventas v
                 WHERE v.cliente_id IS NOT NULL AND {VENTA_VALIDA}
                 GROUP BY v.cliente_id HAVING count(*) >= 2) f)                  AS clientes_frecuentes,
            (SELECT coalesce(round(avg(v.total), 2), 0) FROM ventas v
              WHERE {VENTA_VALIDA})                                              AS ticket_promedio
    """)).mappings().one()


def resumen_inventario(sesion: Session) -> RowMapping:
    return sesion.execute(text("""
        SELECT count(*)                                                 AS total_productos,
               count(*) FILTER (WHERE stock > 0 AND stock <= stock_minimo) AS stock_bajo,
               coalesce(sum(precio * stock), 0)                         AS valor_inventario,
               count(*) FILTER (WHERE stock = 0)                        AS agotados
        FROM productos
    """)).mappings().one()


def gastos_periodo(sesion: Session, unidad: str, puntos: int):
    return sesion.scalar(text(f"""
        SELECT coalesce(sum(monto), 0) FROM gastos
        WHERE fecha >= date_trunc('{unidad}', now()) - (:puntos - 1) * interval '1 {unidad}'
    """), {"puntos": puntos})


def deudas_antiguas(sesion: Session, dias: int) -> RowMapping:
    return sesion.execute(text(f"""
        SELECT count(*) AS ventas, coalesce(sum(saldo), 0) AS saldo FROM ({SALDOS}) s
        WHERE fecha < now() - :dias * interval '1 day'
    """), {"dias": dias}).mappings().one()
