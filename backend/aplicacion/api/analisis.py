from decimal import Decimal

from fastapi import APIRouter

from aplicacion.api.dependencias import SesionBD, UsuarioActual
from aplicacion.esquemas.analisis import Analisis, Periodo, ProductoRanking, PuntoAnalisis, Tablero
from aplicacion.repositorios import estadisticas
from aplicacion.repositorios import ventas as repositorio_ventas
from aplicacion.servicios.ventas import a_publica

enrutador = APIRouter(tags=["Análisis"])


def _promedio(total: Decimal, cantidad: int) -> Decimal:
    return (total / cantidad).quantize(Decimal("0.01")) if cantidad else Decimal("0.00")


@enrutador.get("/tablero", response_model=Tablero)
def tablero(sesion: SesionBD, _: UsuarioActual):
    resumen = estadisticas.resumen_anual(sesion)
    return Tablero(
        anio=resumen["anio"],
        ingresos_anio=resumen["ingresos_anio"],
        pedidos_anio=resumen["pedidos_anio"],
        clientes_nuevos_mes=resumen["clientes_nuevos_mes"],
        ticket_promedio=_promedio(resumen["ingresos_anio"], resumen["pedidos_anio"]),
        ventas_mes=resumen["ventas_mes"],
        tendencia=estadisticas.tendencia_mensual(sesion),
        metodos_pago=estadisticas.totales_por_metodo_pago(sesion),
        pedidos_recientes=[a_publica(v) for v in repositorio_ventas.listar(sesion, None, None, 5)],
    )


@enrutador.get("/analisis", response_model=Analisis)
def analisis(sesion: SesionBD, usuario: UsuarioActual, periodo: Periodo = "diario"):
    """La ganancia solo se envía al administrador."""
    unidad, puntos = estadisticas.VENTANAS[periodo]
    resumen = estadisticas.resumen_periodo(sesion, unidad, puntos)
    ranking = [ProductoRanking(**fila) for fila in estadisticas.ranking_productos(sesion, unidad, puntos)]
    serie = [PuntoAnalisis(**punto) for punto in estadisticas.serie_ingresos(sesion, unidad, puntos)]
    ganancias = {}
    if usuario.rol == "admin":
        filas = {fila["etiqueta"]: fila for fila in estadisticas.ganancia_periodo(sesion, unidad, puntos)}
        for punto in serie:
            if punto.etiqueta in filas:
                punto.ganancia = filas[punto.etiqueta]["ganancia"]
        con_costo = sum((f["con_costo"] for f in filas.values()), Decimal(0))
        conocidas = [f["ganancia"] for f in filas.values() if f["ganancia"] is not None]
        ganancia = sum(conocidas, Decimal(0)) if conocidas else None
        gastos = estadisticas.gastos_periodo(sesion, unidad, puntos)
        ganancias = {
            "gastos": gastos,
            "ganancia_neta": ganancia - gastos if ganancia is not None else None,
            "ganancia": ganancia,
            "margen": round(float(ganancia / con_costo * 100), 1) if con_costo else None,
            "ingresos_sin_costo": sum((f["sin_costo"] for f in filas.values()), Decimal(0)),
        }
    else:
        for producto in ranking:
            producto.ganancia = None
    return Analisis(
        periodo=periodo,
        ventas_periodo=resumen["ventas_periodo"],
        transacciones=resumen["transacciones"],
        unidades_vendidas=resumen["unidades_vendidas"],
        ticket_promedio=_promedio(resumen["ventas_periodo"], resumen["transacciones"]),
        producto_top=ranking[0].producto if ranking else None,
        serie=serie,
        top_productos=ranking,
        **ganancias,
    )
