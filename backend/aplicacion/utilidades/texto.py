def patron_busqueda(texto: str) -> str:
    """Convierte la búsqueda del usuario en un patrón ILIKE literal."""
    escapado = texto.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escapado}%"
