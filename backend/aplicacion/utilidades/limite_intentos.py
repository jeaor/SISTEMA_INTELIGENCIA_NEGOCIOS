"""Límite de intentos en memoria para frenar ataques de fuerza bruta.

Cuenta los eventos de cada clave (por ejemplo, "login:IP:correo") dentro de
una ventana de tiempo deslizante. Al reiniciar el servidor los contadores
vuelven a cero; para varios servidores en paralelo habría que llevar los
contadores a un almacén compartido (Redis, PostgreSQL).
"""

import math
import time
from collections import deque
from threading import Lock


class LimitadorIntentos:
    def __init__(self, maximo: int, ventana_segundos: int) -> None:
        self.maximo = maximo
        self.ventana = ventana_segundos
        self._eventos: dict[str, deque[float]] = {}
        self._bloqueo = Lock()

    def _vigentes(self, clave: str, ahora: float) -> deque[float]:
        eventos = self._eventos.get(clave)
        if eventos is None:
            return deque()
        while eventos and eventos[0] <= ahora - self.ventana:
            eventos.popleft()
        if not eventos:
            del self._eventos[clave]
        return eventos

    def segundos_de_espera(self, clave: str) -> int:
        """0 si la clave puede intentar; si no, cuántos segundos debe esperar."""
        with self._bloqueo:
            ahora = time.monotonic()
            eventos = self._vigentes(clave, ahora)
            if len(eventos) < self.maximo:
                return 0
            return max(1, math.ceil(eventos[0] + self.ventana - ahora))

    def registrar(self, clave: str) -> None:
        with self._bloqueo:
            ahora = time.monotonic()
            self._vigentes(clave, ahora)
            self._eventos.setdefault(clave, deque()).append(ahora)
            # Limpieza ocasional para que las claves viejas no acumulen memoria.
            if len(self._eventos) > 10_000:
                for otra in list(self._eventos):
                    self._vigentes(otra, ahora)

    def olvidar(self, clave: str) -> None:
        with self._bloqueo:
            self._eventos.pop(clave, None)

    def reiniciar(self) -> None:
        with self._bloqueo:
            self._eventos.clear()


# Inicio de sesión: 5 fallos por correo y equipo, y 20 por equipo, cada 15 minutos.
fallos_por_cuenta = LimitadorIntentos(maximo=5, ventana_segundos=15 * 60)
fallos_por_equipo = LimitadorIntentos(maximo=20, ventana_segundos=15 * 60)
# Registro: 5 cuentas nuevas por equipo cada hora.
registros_por_equipo = LimitadorIntentos(maximo=5, ventana_segundos=60 * 60)
# Consulta de DNI: 30 por usuario cada 10 minutos, para que nadie agote el cupo
# mensual del servicio ni lo use para averiguar nombres en masa.
consultas_dni_por_usuario = LimitadorIntentos(maximo=30, ventana_segundos=10 * 60)

TODOS = (fallos_por_cuenta, fallos_por_equipo, registros_por_equipo, consultas_dni_por_usuario)
