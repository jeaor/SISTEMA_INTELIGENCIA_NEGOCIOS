"""Código QR de cobro (Yape/Plin). Solo el administrador puede cambiarlo."""

import base64
import binascii

from sqlalchemy.orm import Session

from aplicacion.esquemas.pagos import QrPagoGuardar, QrPagoPublico
from aplicacion.modelos import QrPago, Usuario
from aplicacion.servicios.errores import ErrorNegocio, NoEncontrado

METODO_QR = "yape_plin"
TAMANO_MAXIMO = 2 * 1024 * 1024  # 2 MB


def _detectar_tipo(contenido: bytes) -> str | None:
    """Identifica la imagen por sus primeros bytes, no por lo que diga el navegador."""
    if contenido.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if contenido.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if contenido[:4] == b"RIFF" and contenido[8:12] == b"WEBP":
        return "image/webp"
    return None


def a_publico(qr: QrPago | None) -> QrPagoPublico:
    if qr is None:
        return QrPagoPublico(configurado=False)
    datos = base64.b64encode(qr.imagen).decode()
    return QrPagoPublico(
        configurado=True,
        metodo_pago=qr.metodo_pago,
        titular=qr.titular,
        imagen=f"data:{qr.tipo_contenido};base64,{datos}",
        actualizado_en=qr.actualizado_en,
    )


def obtener(sesion: Session) -> QrPagoPublico:
    return a_publico(sesion.get(QrPago, METODO_QR))


def guardar(sesion: Session, datos: QrPagoGuardar, administrador: Usuario) -> QrPagoPublico:
    texto = datos.imagen_base64
    if texto.startswith("data:"):
        texto = texto.partition(",")[2]
    try:
        contenido = base64.b64decode(texto, validate=True)
    except (binascii.Error, ValueError) as error:
        raise ErrorNegocio("La imagen no tiene un formato válido.", 422) from error

    if not contenido:
        raise ErrorNegocio("La imagen está vacía.", 422)
    if len(contenido) > TAMANO_MAXIMO:
        raise ErrorNegocio("La imagen supera los 2 MB. Usa una captura más liviana.", 422)
    tipo = _detectar_tipo(contenido)
    if tipo is None:
        raise ErrorNegocio("El archivo debe ser una imagen PNG, JPG o WEBP.", 422)

    qr = sesion.get(QrPago, METODO_QR) or QrPago(metodo_pago=METODO_QR)
    qr.imagen = contenido
    qr.tipo_contenido = tipo
    qr.titular = datos.titular
    qr.actualizado_por = administrador.id
    sesion.add(qr)
    sesion.commit()
    sesion.refresh(qr)
    return a_publico(qr)


def eliminar(sesion: Session) -> None:
    qr = sesion.get(QrPago, METODO_QR)
    if qr is None:
        raise NoEncontrado("No hay un código QR configurado.")
    sesion.delete(qr)
    sesion.commit()
