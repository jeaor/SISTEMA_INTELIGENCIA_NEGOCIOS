from decimal import Decimal
from typing import Annotated

from pydantic import PlainSerializer

# Los montos se validan como Decimal (exactos) y se envían al navegador como
# número JSON, que es lo que espera JavaScript.
Monto = Annotated[Decimal, PlainSerializer(float, return_type=float, when_used="json")]
