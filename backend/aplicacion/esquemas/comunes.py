from decimal import Decimal
from typing import Annotated

from pydantic import Field, PlainSerializer, StringConstraints

# Los montos se validan como Decimal (exactos) y se envían al navegador como
# número JSON, que es lo que espera JavaScript.
Monto = Annotated[Decimal, PlainSerializer(float, return_type=float, when_used="json")]

# Dinero escrito por el usuario; cabe en NUMERIC(10,2).
MontoPositivo = Annotated[Decimal, Field(gt=0, max_digits=10, decimal_places=2)]
MontoNoNegativo = Annotated[Decimal, Field(ge=0, max_digits=10, decimal_places=2)]

Ruc = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^[0-9]{11}$")]


def texto(maximo: int):
    """Texto sin espacios sobrantes y no vacío."""
    return Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=maximo)]


def vacio_a_nulo(valor):
    """Un campo opcional que llega en blanco equivale a no tener dato."""
    return None if isinstance(valor, str) and not valor.strip() else valor
