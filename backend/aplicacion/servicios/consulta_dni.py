"""Nombre de una persona a partir de su DNI, con el servicio externo apisperu.com.

Es una ayuda para no escribir el nombre a mano: nunca lanza errores. Si no hay
token, internet o consultas disponibles, se informa el estado y quien vende
escribe el nombre. Para usar otro proveedor basta con cambiar este archivo.
"""

import logging

import httpx

from aplicacion.configuracion.configuracion_general import obtener_configuracion
from aplicacion.esquemas.clientes import ConsultaDni

registro = logging.getLogger(__name__)

URL_SERVICIO = "https://dniruc.apisperu.com/api/v1/dni/"
SEGUNDOS_MAXIMOS = 6


def esta_configurada() -> bool:
    return bool(_token())


def _token() -> str:
    token = obtener_configuracion().apisperu_token
    return token.get_secret_value().strip() if token else ""


def consultar(dni: str) -> ConsultaDni:
    token = _token()
    if not token:
        return ConsultaDni(estado="no_configurado")
    try:
        # El token va en la cabecera, no en la dirección, para que no quede
        # escrito en registros de servidores intermedios.
        respuesta = httpx.get(
            URL_SERVICIO + dni, headers={"Authorization": f"Bearer {token}"}, timeout=SEGUNDOS_MAXIMOS,
        )
        datos = respuesta.json()
    except (httpx.HTTPError, ValueError) as error:
        # Solo el tipo de error: el mensaje podría incluir el DNI.
        registro.warning("La consulta de DNI falló: %s", type(error).__name__)
        return ConsultaDni(estado="no_disponible")
    if respuesta.status_code != 200 or not isinstance(datos, dict):
        registro.warning("La consulta de DNI respondió con el código %s", respuesta.status_code)
        return ConsultaDni(estado="no_disponible")

    partes = (datos.get(campo) for campo in ("nombres", "apellidoPaterno", "apellidoMaterno"))
    nombre = " ".join(" ".join(p for p in partes if isinstance(p, str)).split()).title()[:150]
    return ConsultaDni(estado="encontrado", nombre=nombre) if nombre else ConsultaDni(estado="no_encontrado")
