"""Crea un usuario administrador o cambia la contraseña de uno existente.

Uso (desde backend, con el entorno virtual activo):

    python crear_administrador.py --email admin@empresa.com
        Pide la contraseña dos veces, sin mostrarla en pantalla.

    python crear_administrador.py --email admin@empresa.com --generar
        Genera una contraseña aleatoria fuerte y la muestra una sola vez.

    python crear_administrador.py --email dueno@empresa.com --nombre "Ana Torres"
        Crea la cuenta si no existe (o la convierte en admin si ya existía).
"""

import argparse
import getpass
import secrets
import sys

from sqlalchemy import select

from aplicacion.configuracion.base_datos import FabricaSesiones
from aplicacion.modelos import Usuario
from aplicacion.utilidades.seguridad import generar_hash

LONGITUD_MINIMA = 12


def pedir_contrasena() -> str:
    while True:
        contrasena = getpass.getpass(f"Nueva contraseña (mínimo {LONGITUD_MINIMA} caracteres): ")
        if len(contrasena) < LONGITUD_MINIMA:
            print(f"Debe tener al menos {LONGITUD_MINIMA} caracteres.")
            continue
        if len(contrasena.encode()) > 72:
            print("Debe tener como máximo 72 bytes.")
            continue
        if getpass.getpass("Repita la contraseña: ") != contrasena:
            print("No coinciden. Inténtelo de nuevo.")
            continue
        return contrasena


def main() -> int:
    parser = argparse.ArgumentParser(description="Crea un administrador o cambia su contraseña.")
    parser.add_argument("--email", required=True, help="Correo del administrador.")
    parser.add_argument("--nombre", default="Administrador", help="Nombre, si se crea la cuenta.")
    parser.add_argument("--generar", action="store_true", help="Generar una contraseña aleatoria.")
    argumentos = parser.parse_args()

    email = argumentos.email.strip().lower()
    contrasena = secrets.token_urlsafe(15) if argumentos.generar else pedir_contrasena()

    with FabricaSesiones() as sesion:
        usuario = sesion.scalar(select(Usuario).where(Usuario.email == email))
        if usuario is None:
            usuario = Usuario(nombre=argumentos.nombre.strip(), email=email, rol="admin")
            sesion.add(usuario)
            accion = "creado"
        else:
            accion = "actualizado" if usuario.rol == "admin" else "actualizado y ahora es administrador"
            usuario.rol = "admin"
        usuario.password_hash = generar_hash(contrasena)
        sesion.commit()

    print(f"Administrador {email} {accion}.")
    if argumentos.generar:
        print(f"Contraseña generada (guárdela ahora, no se volverá a mostrar): {contrasena}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
