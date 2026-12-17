from typing import Literal

from pydantic import BaseModel

from aplicacion.esquemas.comunes import Monto
from aplicacion.esquemas.ventas import PuntoSerie, VentaPublica

Periodo = Literal["diario", "semanal", "mensual"]


class ProductoRanking(BaseModel):
    producto: str
    categoria: str | None
    unidades: int
    ingresos: Monto
    ganancia: Monto | None = None


class PuntoAnalisis(PuntoSerie):
    ganancia: Monto | None = None


class Analisis(BaseModel):
    """Los campos de ganancia son null para los vendedores y cuando ninguna
    venta del periodo tiene costo registrado."""

    periodo: Periodo
    ventas_periodo: Monto
    transacciones: int
    unidades_vendidas: int
    ticket_promedio: Monto
    producto_top: str | None
    ganancia: Monto | None = None
    margen: float | None = None  # Porcentaje sobre los ingresos con costo conocido.
    ingresos_sin_costo: Monto | None = None  # Ventas que la ganancia no incluye.
    gastos: Monto | None = None
    ganancia_neta: Monto | None = None  # Ganancia menos gastos.
    serie: list[PuntoAnalisis]
    top_productos: list[ProductoRanking]


class PuntoTendencia(BaseModel):
    mes: int
    actual: Monto
    anterior: Monto


class TotalMetodoPago(BaseModel):
    metodo_pago: str
    total: Monto
    cantidad: int


class Tablero(BaseModel):
    anio: int
    ingresos_anio: Monto
    pedidos_anio: int
    clientes_nuevos_mes: int
    ticket_promedio: Monto
    ventas_mes: Monto
    tendencia: list[PuntoTendencia]
    metodos_pago: list[TotalMetodoPago]
    pedidos_recientes: list[VentaPublica]
