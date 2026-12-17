class ErrorNegocio(Exception):
    """Regla de negocio incumplida. La API la convierte en una respuesta HTTP."""

    def __init__(self, mensaje: str, codigo_http: int = 400) -> None:
        super().__init__(mensaje)
        self.mensaje = mensaje
        self.codigo_http = codigo_http


class NoEncontrado(ErrorNegocio):
    def __init__(self, mensaje: str) -> None:
        super().__init__(mensaje, 404)


class Conflicto(ErrorNegocio):
    def __init__(self, mensaje: str) -> None:
        super().__init__(mensaje, 409)
