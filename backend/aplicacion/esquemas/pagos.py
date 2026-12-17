from datetime import datetime

from pydantic import BaseModel, Field, field_validator


class QrPagoGuardar(BaseModel):
    # Imagen en base64, con o sin el prefijo "data:image/...;base64,".
    # 2 MB de imagen ocupan unos 2,8 millones de caracteres en base64.
    imagen_base64: str = Field(min_length=1, max_length=2_900_000)
    titular: str | None = Field(default=None, max_length=100)

    @field_validator("titular")
    @classmethod
    def recortar(cls, valor: str | None) -> str | None:
        valor = " ".join(valor.split()) if valor else valor
        return valor or None


class QrPagoPublico(BaseModel):
    configurado: bool
    metodo_pago: str = "yape_plin"
    titular: str | None = None
    imagen: str | None = Field(default=None, description="Data URL lista para usar en <img src>.")
    actualizado_en: datetime | None = None
