"""Pruebas de la API sobre la base de pruebas que crea conftest.py.

Esa base se rehace en cada ejecución con los datos de ejemplo del seed, así
que estas pruebas pueden crear, vender y borrar sin tocar los datos reales.
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from aplicacion.configuracion.base_datos import motor_base_datos
from aplicacion.principal import aplicacion

cliente = TestClient(aplicacion)


@pytest.fixture(autouse=True)
def limites_de_intentos_limpios():
    """Cada prueba empieza sin intentos fallidos acumulados por las anteriores."""
    from aplicacion.utilidades import limite_intentos

    for limitador in limite_intentos.TODOS:
        limitador.reiniciar()
    yield


@pytest.fixture(scope="module")
def cabeceras() -> dict[str, str]:
    """Token de un administrador existente, sin necesitar su contraseña."""
    from aplicacion.utilidades.seguridad import crear_token

    with motor_base_datos.connect() as conexion:
        admin = conexion.execute(
            text("SELECT id, password_hash FROM usuarios WHERE rol = 'admin' ORDER BY created_at LIMIT 1")
        ).first()
    if admin is None:
        pytest.skip("No hay ningún usuario administrador.")
    return {"Authorization": f"Bearer {crear_token(*admin)}"}


def test_salud_confirma_conexion_con_postgresql():
    assert cliente.get("/api/salud").json() == {"api": "ok", "base_datos": "ok"}


def test_endpoints_exigen_sesion():
    assert cliente.get("/api/tablero").status_code == 401
    assert cliente.get("/api/ventas", headers={"Authorization": "Bearer falso"}).status_code == 401


def test_credenciales_incorrectas_no_revelan_si_el_correo_existe():
    existente = cliente.post("/api/autenticacion/iniciar-sesion",
                             json={"email": "admin@empresa.com", "contrasena": "incorrecta"})
    inexistente = cliente.post("/api/autenticacion/iniciar-sesion",
                               json={"email": "nadie@empresa.com", "contrasena": "incorrecta"})
    assert existente.status_code == inexistente.status_code == 401
    assert existente.json() == inexistente.json()


@pytest.mark.parametrize("ruta", [
    "/api/tablero", "/api/ventas", "/api/ventas/resumen", "/api/clientes",
    "/api/clientes/resumen", "/api/productos", "/api/productos/resumen", "/api/categorias",
    "/api/analisis?periodo=diario", "/api/analisis?periodo=semanal", "/api/analisis?periodo=mensual",
])
def test_lecturas_responden(ruta, cabeceras):
    assert cliente.get(ruta, headers=cabeceras).status_code == 200


def test_venta_rechaza_stock_insuficiente_sin_modificar_datos(cabeceras):
    producto = cliente.get("/api/productos", headers=cabeceras).json()[0]
    respuesta = cliente.post("/api/ventas", headers=cabeceras, json={
        "metodo_pago": "efectivo",
        "lineas": [{"producto_id": producto["id"], "cantidad": producto["stock"] + 1}],
    })
    assert respuesta.status_code == 409
    despues = next(p for p in cliente.get("/api/productos", headers=cabeceras).json() if p["id"] == producto["id"])
    assert despues["stock"] == producto["stock"]


def test_frontend_se_sirve_desde_el_backend():
    assert "Business BI" in cliente.get("/login/login.html").text


@pytest.fixture
def registro_abierto(monkeypatch):
    from aplicacion.configuracion.configuracion_general import obtener_configuracion

    monkeypatch.setattr(obtener_configuracion(), "registro_publico_habilitado", True)


def test_registro_publico_cerrado_por_defecto():
    from aplicacion.configuracion.configuracion_general import ConfiguracionGeneral

    assert ConfiguracionGeneral.model_fields["registro_publico_habilitado"].default is False


def test_login_sabe_si_el_registro_esta_abierto(registro_abierto):
    assert cliente.get("/api/autenticacion/registro").json() == {"habilitado": True}


def test_registro_rechaza_correo_ya_registrado(registro_abierto):
    respuesta = cliente.post("/api/autenticacion/registro", json={
        "nombre": "Duplicado", "email": "ADMIN@empresa.com", "contrasena": "OtraClave123",
    })
    assert respuesta.status_code == 409


def test_registro_valida_longitud_de_contrasena():
    respuesta = cliente.post("/api/autenticacion/registro", json={
        "nombre": "Corta", "email": "corta@empresa.com", "contrasena": "123",
    })
    assert respuesta.status_code == 422


def test_registro_se_puede_desactivar(monkeypatch):
    from aplicacion.configuracion.configuracion_general import obtener_configuracion

    monkeypatch.setattr(obtener_configuracion(), "registro_publico_habilitado", False)
    respuesta = cliente.post("/api/autenticacion/registro", json={
        "nombre": "Bloqueado", "email": "bloqueado@empresa.com", "contrasena": "Clave12345",
    })
    assert respuesta.status_code == 403
    assert cliente.get("/api/autenticacion/registro").json() == {"habilitado": False}


@pytest.fixture()
def cabeceras_vendedor():
    """Crea un vendedor temporal, devuelve su token y lo elimina al terminar."""
    from aplicacion.utilidades.seguridad import crear_token, generar_hash

    password_hash = generar_hash("Clave12345")
    with motor_base_datos.begin() as conexion:
        usuario_id = conexion.execute(text(
            "INSERT INTO usuarios (nombre, email, password_hash, rol) "
            "VALUES ('Vendedor de prueba', 'vendedor.pytest@empresa.com', :h, 'vendedor') RETURNING id"
        ), {"h": password_hash}).scalar_one()
    try:
        yield {"Authorization": f"Bearer {crear_token(usuario_id, password_hash)}"}
    finally:
        with motor_base_datos.begin() as conexion:
            conexion.execute(text("DELETE FROM usuarios WHERE id = :id"), {"id": usuario_id})


def test_vendedor_no_puede_eliminar_productos_ni_anular_ventas(cabeceras, cabeceras_vendedor):
    producto = cliente.get("/api/productos", headers=cabeceras).json()[0]
    venta = cliente.get("/api/ventas", headers=cabeceras).json()[0]

    eliminar = cliente.delete(f"/api/productos/{producto['id']}", headers=cabeceras_vendedor)
    anular = cliente.post(f"/api/ventas/{venta['id']}/anular", headers=cabeceras_vendedor)
    assert eliminar.status_code == anular.status_code == 403
    assert "administrador" in eliminar.json()["detail"]

    # Nada cambió: el producto sigue existiendo y la venta conserva su estado.
    ids = {p["id"] for p in cliente.get("/api/productos", headers=cabeceras).json()}
    assert producto["id"] in ids
    estado = next(v["estado"] for v in cliente.get("/api/ventas", headers=cabeceras).json() if v["id"] == venta["id"])
    assert estado == venta["estado"]


def test_vendedor_si_puede_consultar(cabeceras_vendedor):
    assert cliente.get("/api/tablero", headers=cabeceras_vendedor).status_code == 200


def test_qr_yape_plin_lo_consulta_cualquier_usuario(cabeceras_vendedor):
    respuesta = cliente.get("/api/pagos/qr-yape-plin", headers=cabeceras_vendedor)
    assert respuesta.status_code == 200
    assert "configurado" in respuesta.json()


def test_vendedor_no_puede_cambiar_ni_borrar_el_qr(cabeceras_vendedor):
    imagen_png = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=="
    guardar = cliente.put("/api/pagos/qr-yape-plin", headers=cabeceras_vendedor,
                          json={"imagen_base64": imagen_png, "titular": "Ladrón"})
    borrar = cliente.delete("/api/pagos/qr-yape-plin", headers=cabeceras_vendedor)
    assert guardar.status_code == borrar.status_code == 403


@pytest.mark.parametrize("contenido", [
    "data:image/png;base64,SG9sYQ==",          # base64 válido pero no es una imagen
    "esto no es base64 !!!",
])
def test_qr_rechaza_archivos_que_no_son_imagenes(cabeceras, contenido):
    respuesta = cliente.put("/api/pagos/qr-yape-plin", headers=cabeceras, json={"imagen_base64": contenido})
    assert respuesta.status_code == 422


# ------------------------------------------------- Correcciones de seguridad

def test_vendedor_no_puede_cambiar_precios_ni_stock_minimo(cabeceras, cabeceras_vendedor):
    producto = cliente.get("/api/productos", headers=cabeceras).json()[0]
    for cambio in ({"precio": "0.10"}, {"stock_minimo": 0}, {"stock": producto["stock"], "precio": "0.10"}):
        respuesta = cliente.patch(f"/api/productos/{producto['id']}", headers=cabeceras_vendedor, json=cambio)
        assert respuesta.status_code == 403, cambio
    despues = next(p for p in cliente.get("/api/productos", headers=cabeceras).json() if p["id"] == producto["id"])
    assert despues["precio"] == producto["precio"]
    assert despues["stock_minimo"] == producto["stock_minimo"]


def test_el_stock_no_se_cambia_sin_dejar_movimiento(cabeceras):
    producto = cliente.get("/api/productos", headers=cabeceras).json()[0]
    respuesta = cliente.patch(f"/api/productos/{producto['id']}", headers=cabeceras, json={"stock": 999})
    assert respuesta.status_code == 422


def test_vendedor_no_puede_eliminar_clientes(cabeceras, cabeceras_vendedor):
    clientes = cliente.get("/api/clientes", headers=cabeceras).json()
    if not clientes:
        pytest.skip("No hay clientes.")
    respuesta = cliente.delete(f"/api/clientes/{clientes[0]['id']}", headers=cabeceras_vendedor)
    assert respuesta.status_code == 403


def test_login_se_bloquea_tras_cinco_fallos():
    datos = {"email": "fuerza.bruta@ejemplo.com", "contrasena": "incorrecta"}
    codigos = [cliente.post("/api/autenticacion/iniciar-sesion", json=datos).status_code for _ in range(6)]
    assert codigos == [401] * 5 + [429]
    bloqueado = cliente.post("/api/autenticacion/iniciar-sesion", json=datos)
    assert int(bloqueado.headers["Retry-After"]) > 0
    assert "Demasiados intentos" in bloqueado.json()["detail"]


def test_login_limita_por_equipo_aunque_cambie_el_correo():
    codigos = [
        cliente.post("/api/autenticacion/iniciar-sesion",
                     json={"email": f"usuario{i}@ejemplo.com", "contrasena": "x"}).status_code
        for i in range(21)
    ]
    assert codigos[:20] == [401] * 20 and codigos[20] == 429


def test_registro_limitado_por_equipo(registro_abierto):
    # Correo ya registrado: se cuenta el intento sin crear ninguna cuenta.
    datos = {"nombre": "Spam", "email": "admin@empresa.com", "contrasena": "Clave12345"}
    codigos = [cliente.post("/api/autenticacion/registro", json=datos).status_code for _ in range(6)]
    assert codigos == [409] * 5 + [429]


def test_api_no_usa_superusuario_de_postgresql():
    with motor_base_datos.connect() as conexion:
        superusuario, puede_crear = conexion.execute(text(
            "SELECT rolsuper, has_schema_privilege('public', 'CREATE') FROM pg_roles WHERE rolname = current_user"
        )).one()
    assert not superusuario and not puede_crear


def test_seed_no_contiene_contrasenas_utilizables():
    from pathlib import Path

    script = (Path(__file__).resolve().parents[1] / "base_datos" / "esquema_inicial.sql").read_text(encoding="utf-8")
    assert "$2b$" not in script and "Admin123!" not in script


def test_categoria_duplicada_se_rechaza_sin_importar_mayusculas(cabeceras):
    existente = cliente.get("/api/categorias", headers=cabeceras).json()
    if not existente:
        pytest.skip("No hay categorías en el seed.")
    nombre = f"  {existente[0]['nombre'].upper()}  "
    respuesta = cliente.post("/api/categorias", headers=cabeceras, json={"nombre": nombre})
    assert respuesta.status_code == 409
    assert len(cliente.get("/api/categorias", headers=cabeceras).json()) == len(existente)


def test_categoria_con_nombre_vacio_se_rechaza(cabeceras):
    assert cliente.post("/api/categorias", headers=cabeceras, json={"nombre": "   "}).status_code == 422



def test_registro_publico_no_permite_elegir_rol():
    respuesta = cliente.post("/api/autenticacion/registro", json={
        "nombre": "Intruso", "email": "intruso@empresa.com", "contrasena": "Clave12345", "rol": "admin",
    })
    assert respuesta.status_code == 422
    with motor_base_datos.connect() as conexion:
        creado = conexion.execute(text("SELECT 1 FROM usuarios WHERE email = 'intruso@empresa.com'")).first()
    assert creado is None


def test_vendedor_no_puede_gestionar_usuarios(cabeceras_vendedor):
    assert cliente.get("/api/usuarios", headers=cabeceras_vendedor).status_code == 403
    crear = cliente.post("/api/usuarios", headers=cabeceras_vendedor, json={
        "nombre": "Intruso", "email": "intruso@empresa.com", "contrasena": "Clave12345", "rol": "admin",
    })
    assert crear.status_code == 403


def test_administrador_lista_usuarios(cabeceras):
    respuesta = cliente.get("/api/usuarios", headers=cabeceras)
    assert respuesta.status_code == 200
    assert all("password_hash" not in u for u in respuesta.json())


def test_administrador_no_puede_cambiar_su_propio_rol(cabeceras):
    yo = cliente.get("/api/autenticacion/yo", headers=cabeceras).json()
    respuesta = cliente.patch(f"/api/usuarios/{yo['id']}/rol", headers=cabeceras, json={"rol": "vendedor"})
    assert respuesta.status_code == 400
    assert cliente.get("/api/autenticacion/yo", headers=cabeceras).json()["rol"] == "admin"


@pytest.fixture
def cliente_reversible():
    """Cliente cuya sesión de base de datos vive dentro de una transacción que se
    deshace al terminar: lo que la prueba borre o cree nunca queda guardado,
    aunque el código bajo prueba falle."""
    from sqlalchemy.orm import Session

    from aplicacion.configuracion.base_datos import obtener_sesion

    conexion = motor_base_datos.connect()
    transaccion = conexion.begin()
    # create_savepoint: los commit() del código solo cierran un savepoint.
    sesion = Session(bind=conexion, join_transaction_mode="create_savepoint")
    aplicacion.dependency_overrides[obtener_sesion] = lambda: sesion
    try:
        yield TestClient(aplicacion), conexion
    finally:
        aplicacion.dependency_overrides.pop(obtener_sesion, None)
        sesion.close()
        transaccion.rollback()
        conexion.close()


def test_vendedor_no_puede_eliminar_usuarios(cliente_reversible, cabeceras, cabeceras_vendedor):
    cliente_tx, _ = cliente_reversible
    otro = cliente_tx.get("/api/usuarios", headers=cabeceras).json()[0]
    assert cliente_tx.delete(f"/api/usuarios/{otro['id']}", headers=cabeceras_vendedor).status_code == 403


def test_eliminar_usuario_inexistente_responde_404(cabeceras):
    import uuid

    assert cliente.delete(f"/api/usuarios/{uuid.uuid4()}", headers=cabeceras).status_code == 404


def test_administrador_no_puede_eliminarse_a_si_mismo(cliente_reversible, cabeceras):
    cliente_tx, _ = cliente_reversible
    yo = cliente_tx.get("/api/autenticacion/yo", headers=cabeceras).json()
    assert cliente_tx.delete(f"/api/usuarios/{yo['id']}", headers=cabeceras).status_code == 400


def test_no_se_elimina_un_usuario_con_ventas(cliente_reversible, cabeceras, dos_productos):
    cliente_tx, _ = cliente_reversible
    datos = {"email": "con.ventas@empresa.com", "contrasena": "Clave12345"}
    creado = cliente_tx.post("/api/usuarios", headers=cabeceras, json={**datos, "nombre": "Con ventas", "rol": "vendedor"})
    token = cliente_tx.post("/api/autenticacion/iniciar-sesion", json=datos).json()["token"]
    assert _vender(cliente_tx, {"Authorization": f"Bearer {token}"}, (dos_productos[0], 1)).status_code == 201
    assert cliente_tx.delete(f"/api/usuarios/{creado.json()['id']}", headers=cabeceras).status_code == 409


def test_administrador_elimina_cuenta_sin_ventas(cliente_reversible, cabeceras):
    cliente_tx, conexion = cliente_reversible
    creado = cliente_tx.post("/api/usuarios", headers=cabeceras, json={
        "nombre": "Temporal", "email": "temporal.eliminar@empresa.com", "contrasena": "Clave12345", "rol": "vendedor",
    })
    assert creado.status_code == 201
    assert cliente_tx.delete(f"/api/usuarios/{creado.json()['id']}", headers=cabeceras).status_code == 204
    emails = {u["email"] for u in cliente_tx.get("/api/usuarios", headers=cabeceras).json()}
    assert "temporal.eliminar@empresa.com" not in emails


# ------------------------------------- Venta múltiple, costos y movimientos

@pytest.fixture
def dos_productos(cliente_reversible, cabeceras):
    """Uno con costo conocido y otro sin costo; desaparecen al terminar la prueba."""
    cliente_tx, _ = cliente_reversible
    creados = []
    for sku, precio, costo in (("PYTEST-A", "10.00", "6.00"), ("PYTEST-B", "5.00", None)):
        respuesta = cliente_tx.post("/api/productos", headers=cabeceras, json={
            "sku": sku, "nombre": sku, "precio": precio, "costo": costo, "stock": 10,
        })
        assert respuesta.status_code == 201, respuesta.text
        creados.append(respuesta.json())
    return creados


def _vender(cliente_tx, cabeceras, *lineas):
    return cliente_tx.post("/api/ventas", headers=cabeceras, json={
        "metodo_pago": "efectivo",
        "lineas": [{"producto_id": p["id"], "cantidad": n} for p, n in lineas],
    })


def _stock(cliente_tx, cabeceras, producto):
    return cliente_tx.get(f"/api/productos?buscar={producto['sku']}", headers=cabeceras).json()[0]["stock"]


def test_venta_con_varios_productos_y_anulacion_dejan_historial(cliente_reversible, cabeceras, dos_productos):
    cliente_tx, _ = cliente_reversible
    a, b = dos_productos
    venta = _vender(cliente_tx, cabeceras, (a, 2), (b, 3))
    assert venta.status_code == 201
    assert venta.json()["total"] == 35 and len(venta.json()["lineas"]) == 2
    assert (_stock(cliente_tx, cabeceras, a), _stock(cliente_tx, cabeceras, b)) == (8, 7)

    anulada = cliente_tx.post(f"/api/ventas/{venta.json()['id']}/anular", headers=cabeceras)
    assert anulada.status_code == 200
    assert (_stock(cliente_tx, cabeceras, a), _stock(cliente_tx, cabeceras, b)) == (10, 10)

    historial = cliente_tx.get(f"/api/productos/{a['id']}/movimientos", headers=cabeceras).json()
    assert [(m["tipo"], m["cantidad"], m["stock_resultante"]) for m in historial] == [
        ("anulacion", 2, 10), ("venta", -2, 8), ("inicial", 10, 10),
    ]
    assert all(m["usuario"] for m in historial)


def test_si_falta_stock_de_un_producto_no_se_vende_ninguno(cliente_reversible, cabeceras, dos_productos):
    cliente_tx, _ = cliente_reversible
    a, b = dos_productos
    assert _vender(cliente_tx, cabeceras, (a, 1), (b, 11)).status_code == 409
    assert _stock(cliente_tx, cabeceras, a) == 10


def test_ganancia_usa_el_costo_del_momento_de_la_venta(cliente_reversible, cabeceras, dos_productos):
    cliente_tx, _ = cliente_reversible
    a, b = dos_productos
    antes = cliente_tx.get("/api/analisis", headers=cabeceras).json()
    assert _vender(cliente_tx, cabeceras, (a, 2), (b, 3)).status_code == 201
    cambio = cliente_tx.patch(f"/api/productos/{a['id']}", headers=cabeceras, json={"costo": "9.00"})
    assert cambio.status_code == 200 and cambio.json()["costo"] == 9

    despues = cliente_tx.get("/api/analisis", headers=cabeceras).json()
    assert despues["ganancia"] - (antes["ganancia"] or 0) == pytest.approx(8)  # 2 x (10 - 6)
    assert despues["ingresos_sin_costo"] - antes["ingresos_sin_costo"] == pytest.approx(15)
    assert despues["margen"] is not None


def test_costo_se_puede_dejar_sin_registrar(cliente_reversible, cabeceras, dos_productos):
    cliente_tx, _ = cliente_reversible
    ruta = f"/api/productos/{dos_productos[0]['id']}"
    respuesta = cliente_tx.patch(ruta, headers=cabeceras, json={"costo": None, "precio": None})
    assert respuesta.json()["costo"] is None and respuesta.json()["precio"] == 10


def test_vendedor_no_ve_costos_ni_ganancias(cliente_reversible, cabeceras, cabeceras_vendedor, dos_productos):
    cliente_tx, _ = cliente_reversible
    a, _ = dos_productos
    assert _vender(cliente_tx, cabeceras, (a, 1)).status_code == 201
    productos = cliente_tx.get("/api/productos", headers=cabeceras_vendedor).json()
    assert all(p["costo"] is None for p in productos)
    analisis = cliente_tx.get("/api/analisis", headers=cabeceras_vendedor).json()
    assert analisis["ganancia"] is analisis["margen"] is analisis["ingresos_sin_costo"] is None
    assert all(x["ganancia"] is None for x in analisis["serie"] + analisis["top_productos"])
    crear = cliente_tx.post("/api/productos", headers=cabeceras_vendedor, json={
        "sku": "PYTEST-C", "nombre": "C", "precio": "2", "costo": "1",
    })
    assert crear.status_code == 403


@pytest.mark.parametrize(("tipo", "cantidad", "codigo", "final"), [
    ("entrada", 5, 201, 15), ("salida", 4, 201, 6), ("conteo", 0, 201, 0),
    ("salida", 11, 409, 10), ("conteo", 10, 422, 10), ("entrada", 0, 422, 10),
])
def test_movimientos_manuales(
    cliente_reversible, cabeceras, dos_productos, tipo, cantidad, codigo, final
):
    cliente_tx, conexion = cliente_reversible
    ruta = f"/api/productos/{dos_productos[0]['id']}/movimientos"
    respuesta = cliente_tx.post(ruta, headers=cabeceras, json={
        "tipo": tipo, "cantidad": cantidad, "motivo": "Prueba automática",
    })
    assert respuesta.status_code == codigo, respuesta.text
    assert _stock(cliente_tx, cabeceras, dos_productos[0]) == final


def test_movimiento_exige_motivo(cabeceras):
    producto = cliente.get("/api/productos", headers=cabeceras).json()[0]
    respuesta = cliente.post(f"/api/productos/{producto['id']}/movimientos", headers=cabeceras,
                             json={"tipo": "entrada", "cantidad": 1, "motivo": "  "})
    assert respuesta.status_code == 422


def test_la_api_no_puede_alterar_el_historial_de_stock():
    with motor_base_datos.connect() as conexion:
        modificar, borrar, insertar = conexion.execute(text(
            "SELECT has_table_privilege('movimientos_stock', 'UPDATE'), "
            "has_table_privilege('movimientos_stock', 'DELETE'), "
            "has_table_privilege('movimientos_stock', 'INSERT')"
        )).one()
    assert insertar and not modificar and not borrar


# ------------------------------------------- Sesiones y copia de seguridad

@pytest.fixture
def admin_temporal(cliente_reversible, cabeceras):
    """Administrador con contraseña conocida; desaparece al terminar la prueba."""
    cliente_tx, _ = cliente_reversible
    datos = {"email": "admin.pytest@empresa.com", "contrasena": "Clave12345"}
    creado = cliente_tx.post("/api/usuarios", headers=cabeceras, json={**datos, "nombre": "Temporal", "rol": "admin"})
    assert creado.status_code == 201

    def entrar():
        token = cliente_tx.post("/api/autenticacion/iniciar-sesion", json=datos).json()["token"]
        return {"Authorization": f"Bearer {token}"}

    return cliente_tx, entrar


def test_cambiar_contrasena_cierra_las_otras_sesiones(admin_temporal):
    cliente_tx, entrar = admin_temporal
    esta, otra = entrar(), entrar()
    cambio = cliente_tx.put("/api/autenticacion/contrasena", headers=esta, json={
        "contrasena_actual": "Clave12345", "contrasena_nueva": "OtraClave678",
    })
    assert cambio.status_code == 200
    nueva = {"Authorization": f"Bearer {cambio.json()['token']}"}
    assert cliente_tx.get("/api/autenticacion/yo", headers=otra).status_code == 401
    assert cliente_tx.get("/api/autenticacion/yo", headers=esta).status_code == 401
    assert cliente_tx.get("/api/autenticacion/yo", headers=nueva).status_code == 200


def test_respaldo_solo_para_administradores(cabeceras_vendedor):
    datos = {"contrasena": "Clave12345"}
    assert cliente.post("/api/respaldo", json=datos).status_code == 401
    assert cliente.post("/api/respaldo", headers=cabeceras_vendedor, json=datos).status_code == 403


def test_respaldo_exige_la_contrasena_y_limita_intentos(admin_temporal):
    cliente_tx, entrar = admin_temporal
    sesion = entrar()
    codigos = [
        cliente_tx.post("/api/respaldo", headers=sesion, json={"contrasena": "incorrecta"}).status_code
        for _ in range(6)
    ]
    assert codigos == [400] * 5 + [429]


def test_administrador_descarga_el_respaldo(admin_temporal):
    cliente_tx, entrar = admin_temporal
    respuesta = cliente_tx.post("/api/respaldo", headers=entrar(), json={"contrasena": "Clave12345"})
    assert respuesta.status_code == 200, respuesta.text
    assert respuesta.content.startswith(b"PGDMP")
    assert ".dump" in respuesta.headers["Content-Disposition"]


def test_respaldo_avisa_si_falta_pg_dump(admin_temporal, monkeypatch):
    from aplicacion.configuracion.configuracion_general import obtener_configuracion

    monkeypatch.setattr(obtener_configuracion(), "ruta_pg_dump", "C:/no/existe/pg_dump.exe")
    cliente_tx, entrar = admin_temporal
    respuesta = cliente_tx.post("/api/respaldo", headers=entrar(), json={"contrasena": "Clave12345"})
    assert respuesta.status_code == 500 and "copia de seguridad" in respuesta.json()["detail"]


# ------------------------------------------- Edición y listas completas

def test_administrador_corrige_los_datos_del_producto(cliente_reversible, cabeceras, dos_productos):
    cliente_tx, _ = cliente_reversible
    a, _ = dos_productos
    venta = _vender(cliente_tx, cabeceras, (a, 1)).json()
    ruta = f"/api/productos/{a['id']}"
    cambio = cliente_tx.patch(ruta, headers=cabeceras, json={"nombre": "  Nombre corregido "})
    assert cambio.status_code == 200
    assert (cambio.json()["nombre"], cambio.json()["sku"], cambio.json()["precio"]) == ("Nombre corregido", a["sku"], 10)
    vista = next(v for v in cliente_tx.get("/api/ventas", headers=cabeceras).json() if v["id"] == venta["id"])
    assert vista["lineas"][0]["producto"] == "Nombre corregido" and vista["total"] == 10

    assert cliente_tx.patch(ruta, headers=cabeceras, json={"nombre": "  "}).status_code == 422
    # El SKU queda fijo desde que se crea el producto.
    assert cliente_tx.patch(ruta, headers=cabeceras, json={"sku": "OTRO"}).status_code == 422


def test_vendedor_no_puede_cambiar_el_nombre_del_producto(cabeceras, cabeceras_vendedor):
    producto = cliente.get("/api/productos", headers=cabeceras).json()[0]
    respuesta = cliente.patch(f"/api/productos/{producto['id']}", headers=cabeceras_vendedor, json={"nombre": "X"})
    assert respuesta.status_code == 403


def test_editar_cliente(cliente_reversible, cabeceras, cabeceras_vendedor):
    cliente_tx, _ = cliente_reversible
    uno, otro = (
        cliente_tx.post("/api/clientes", headers=cabeceras, json={"nombre": n, "email": f"{n}@pytest.pe"}).json()
        for n in ("uno", "otro")
    )
    ruta = f"/api/clientes/{uno['id']}"
    nuevo = {"nombre": "Uno Corregido", "email": None, "telefono": "999"}
    assert cliente_tx.put(ruta, headers=cabeceras_vendedor, json=nuevo).status_code == 204
    visto = cliente_tx.get("/api/clientes?buscar=Uno Corregido", headers=cabeceras).json()[0]
    assert {k: visto[k] for k in nuevo} == nuevo and visto["id"] == uno["id"]
    assert cliente_tx.put(ruta, headers=cabeceras, json={"nombre": " "}).status_code == 422
    assert cliente_tx.put(ruta, headers=cabeceras, json={"nombre": "X", "email": otro["email"]}).status_code == 409


@pytest.mark.parametrize("ruta", ["/api/ventas", "/api/clientes", "/api/productos"])
def test_las_paginas_recorren_la_lista_completa_sin_repetir(ruta, cabeceras):
    completa = [x["id"] for x in cliente.get(ruta, headers=cabeceras).json()]
    paginas = [
        x["id"] for n in range(len(completa) + 1)
        for x in cliente.get(f"{ruta}?limite=1&desplazamiento={n}", headers=cabeceras).json()
    ]
    assert paginas == completa


# ------------------------- Caja, crédito, descuentos, devoluciones y compras

@pytest.fixture
def cliente_credito(cliente_reversible, cabeceras):
    return cliente_reversible[0].post("/api/clientes", headers=cabeceras, json={"nombre": "Fiado pytest"}).json()


def _venta(cliente_tx, cabeceras, *lineas, **datos):
    return cliente_tx.post("/api/ventas", headers=cabeceras, json={
        "metodo_pago": "efectivo", **datos,
        "lineas": [{"producto_id": p["id"], "cantidad": n} for p, n in lineas],
    })


def test_descuento_se_reparte_exacto_y_la_devolucion_lo_respeta(cliente_reversible, cabeceras, dos_productos):
    cliente_tx, _ = cliente_reversible
    a, b = dos_productos
    antes = cliente_tx.get("/api/analisis", headers=cabeceras).json()
    venta = _venta(cliente_tx, cabeceras, (a, 3), (b, 1), descuento="1.00").json()
    assert (venta["subtotal"], venta["descuento"], venta["total"], venta["pagado"]) == (35, 1, 34, 34)

    linea = next(x for x in venta["lineas"] if x["producto"] == a["sku"])
    ruta = f"/api/ventas/{venta['id']}/devoluciones"
    devuelta = cliente_tx.post(ruta, headers=cabeceras, json={"lineas": [{"detalle_id": linea["id"], "cantidad": 1}]})
    assert devuelta.status_code == 200, devuelta.text
    devuelta = devuelta.json()
    # La línea costó 30 - 0.86 de descuento; una de tres unidades son 9.71.
    assert (devuelta["devuelto"], devuelta["total"], devuelta["pagado"]) == (9.71, 24.29, 24.29)
    assert _stock(cliente_tx, cabeceras, a) == 8
    despues = cliente_tx.get("/api/analisis", headers=cabeceras).json()
    assert despues["ventas_periodo"] - antes["ventas_periodo"] == pytest.approx(24.29)
    assert despues["ganancia"] - (antes["ganancia"] or 0) == pytest.approx(30 - 0.86 - 9.71 - 12)

    demasiadas = {"lineas": [{"detalle_id": linea["id"], "cantidad": 3}]}
    assert cliente_tx.post(ruta, headers=cabeceras, json=demasiadas).status_code == 409

    anulada = cliente_tx.post(f"/api/ventas/{venta['id']}/anular", headers=cabeceras).json()
    assert anulada["estado"] == "anulado" and anulada["pagado"] == 0
    assert (_stock(cliente_tx, cabeceras, a), _stock(cliente_tx, cabeceras, b)) == (10, 10)


def test_descuento_maximo(cabeceras_vendedor, cliente_reversible, cabeceras, dos_productos):
    cliente_tx, _ = cliente_reversible
    a, _ = dos_productos
    cliente_tx.patch("/api/negocio", headers=cabeceras, json={"descuento_vendedor": 10})
    assert _venta(cliente_tx, cabeceras, (a, 1), descuento="10.01").status_code == 422
    assert _venta(cliente_tx, cabeceras_vendedor, (a, 1), descuento="1.01").status_code == 403
    assert _venta(cliente_tx, cabeceras_vendedor, (a, 1), descuento="1.00").status_code == 201
    assert _venta(cliente_tx, cabeceras, (a, 1), descuento="10.00").json()["total"] == 0


def test_credito_exige_cliente_y_se_paga_por_partes(cliente_reversible, cabeceras, dos_productos, cliente_credito):
    cliente_tx, _ = cliente_reversible
    a, _ = dos_productos
    assert _venta(cliente_tx, cabeceras, (a, 3), metodo_pago="credito").status_code == 422
    venta = _venta(cliente_tx, cabeceras, (a, 3), metodo_pago="credito", cliente_id=cliente_credito["id"]).json()
    assert (venta["estado"], venta["saldo"]) == ("pendiente", 30)

    def deuda():
        return cliente_tx.get("/api/clientes?buscar=Fiado pytest", headers=cabeceras).json()[0]["deuda"]

    ruta = f"/api/ventas/{venta['id']}/pagos"
    assert deuda() == 30
    assert cliente_tx.post(ruta, headers=cabeceras, json={"metodo_pago": "yape_plin", "monto": 31}).status_code == 422
    parcial = cliente_tx.post(ruta, headers=cabeceras, json={"metodo_pago": "yape_plin", "monto": 12}).json()
    assert (parcial["estado"], parcial["saldo"], deuda()) == ("pendiente", 18, 18)

    # Devolver dos unidades (20) cubre los 18 que debía y reembolsa los otros 2.
    devuelta = cliente_tx.post(f"/api/ventas/{venta['id']}/devoluciones", headers=cabeceras, json={
        "lineas": [{"detalle_id": venta["lineas"][0]["id"], "cantidad": 2}], "metodo_pago": "yape_plin",
    }).json()
    assert (devuelta["estado"], devuelta["total"], devuelta["pagado"], deuda()) == ("completado", 10, 10, 0)
    assert cliente_tx.post(ruta, headers=cabeceras, json={"metodo_pago": "efectivo", "monto": 1}).status_code == 409


def test_caja_cuadra_con_ventas_retiros_gastos_y_anulaciones(cliente_reversible, cabeceras, dos_productos):
    cliente_tx, _ = cliente_reversible
    a, _ = dos_productos
    caja = lambda: cliente_tx.get("/api/caja", headers=cabeceras).json()  # noqa: E731
    if caja():
        cliente_tx.post("/api/caja/cerrar", headers=cabeceras, json={"monto_contado": 0})
    assert cliente_tx.post("/api/caja/cerrar", headers=cabeceras, json={"monto_contado": 0}).status_code == 409
    assert cliente_tx.post("/api/caja/abrir", headers=cabeceras, json={"monto_inicial": "50"}).status_code == 201
    assert cliente_tx.post("/api/caja/abrir", headers=cabeceras, json={"monto_inicial": "1"}).status_code == 409

    venta = _venta(cliente_tx, cabeceras, (a, 3)).json()
    _venta(cliente_tx, cabeceras, (a, 1), metodo_pago="tarjeta")
    assert caja()["esperado"] == 80  # La tarjeta no entra en la caja.

    def mover(tipo, monto):
        return cliente_tx.post("/api/caja/movimientos", headers=cabeceras,
                               json={"tipo": tipo, "monto": monto, "motivo": "prueba"})

    assert mover("retiro", 81).status_code == 409
    assert mover("retiro", 20).json()["esperado"] == 60
    hoy = caja()["abierta_en"][:10]
    gasto = cliente_tx.post("/api/gastos", headers=cabeceras, json={
        "fecha": hoy, "categoria": "Luz", "monto": 15, "desde_caja": True}).json()
    assert caja()["esperado"] == 45
    assert cliente_tx.delete(f"/api/gastos/{gasto['id']}", headers=cabeceras).status_code == 204
    assert caja()["esperado"] == 60
    cliente_tx.post(f"/api/ventas/{venta['id']}/anular", headers=cabeceras)
    assert (caja()["reembolsos"], caja()["esperado"]) == (30, 30)

    cerrada = cliente_tx.post("/api/caja/cerrar", headers=cabeceras, json={"monto_contado": 28}).json()
    assert (cerrada["esperado"], cerrada["diferencia"]) == (30, -2)
    assert caja() is None
    assert cliente_tx.get("/api/caja/historial", headers=cabeceras).json()[0]["id"] == cerrada["id"]


def test_vendedor_solo_ve_sus_cajas(cliente_reversible, cabeceras, cabeceras_vendedor):
    cliente_tx, _ = cliente_reversible
    cliente_tx.post("/api/caja/abrir", headers=cabeceras, json={"monto_inicial": 0})
    cliente_tx.post("/api/caja/cerrar", headers=cabeceras, json={"monto_contado": 0})
    assert cliente_tx.get("/api/caja/historial", headers=cabeceras).json()
    assert cliente_tx.get("/api/caja/historial", headers=cabeceras_vendedor).json() == []


def test_compra_suma_stock_y_actualiza_costo(cliente_reversible, cabeceras, dos_productos):
    cliente_tx, _ = cliente_reversible
    a, b = dos_productos
    proveedor = cliente_tx.post("/api/proveedores", headers=cabeceras, json={"nombre": "Prov pytest", "ruc": ""}).json()
    assert proveedor["ruc"] is None
    assert cliente_tx.post("/api/proveedores", headers=cabeceras, json={"nombre": "Prov pytest"}).status_code == 409
    assert cliente_tx.post("/api/proveedores", headers=cabeceras, json={"nombre": "X", "ruc": "12"}).status_code == 422

    def comprar(*lineas):
        return cliente_tx.post("/api/compras", headers=cabeceras, json={
            "proveedor_id": proveedor["id"], "comprobante": "F001-1",
            "lineas": [{"producto_id": p["id"], "cantidad": n, "costo_unitario": c} for p, n, c in lineas]})

    assert comprar((a, 1, "1"), (a, 2, "1")).status_code == 422
    compra = comprar((a, 5, "7.50"), (b, 2, "3"))
    assert compra.status_code == 201 and compra.json()["total"] == 43.5
    producto = cliente_tx.get(f"/api/productos?buscar={b['sku']}", headers=cabeceras).json()[0]
    assert (producto["stock"], producto["costo"]) == (12, 3)
    assert cliente_tx.delete(f"/api/productos/{b['id']}", headers=cabeceras).status_code == 409
    assert cliente_tx.delete(f"/api/proveedores/{proveedor['id']}", headers=cabeceras).status_code == 409

    ruta = f"/api/compras/{compra.json()['id']}"
    _vender(cliente_tx, cabeceras, (b, 11))
    assert cliente_tx.delete(ruta, headers=cabeceras).status_code == 409
    assert _stock(cliente_tx, cabeceras, a) == 15  # No se retiró nada a medias.
    cliente_tx.post(f"/api/productos/{b['id']}/movimientos", headers=cabeceras,
                    json={"tipo": "entrada", "cantidad": 5, "motivo": "prueba"})
    assert cliente_tx.delete(ruta, headers=cabeceras).status_code == 204
    assert (_stock(cliente_tx, cabeceras, a), _stock(cliente_tx, cabeceras, b)) == (10, 4)


def test_gastos_se_restan_de_la_ganancia(cliente_reversible, cabeceras, dos_productos):
    cliente_tx, _ = cliente_reversible
    _vender(cliente_tx, cabeceras, (dos_productos[0], 1))
    antes = cliente_tx.get("/api/analisis", headers=cabeceras).json()
    hoy = antes["serie"][-1]["etiqueta"]
    gasto = {"fecha": hoy, "categoria": "Alquiler", "monto": "25.50"}
    assert cliente_tx.post("/api/gastos", headers=cabeceras, json=gasto).status_code == 201
    assert cliente_tx.post("/api/gastos", headers=cabeceras, json={**gasto, "fecha": "2999-01-01"}).status_code == 422
    despues = cliente_tx.get("/api/analisis", headers=cabeceras).json()
    assert despues["ganancia"] == antes["ganancia"]
    assert antes["ganancia_neta"] - despues["ganancia_neta"] == pytest.approx(25.5)


@pytest.mark.parametrize(("metodo", "ruta"), [
    ("GET", "/api/proveedores"), ("GET", "/api/compras"), ("GET", "/api/gastos"), ("PATCH", "/api/negocio"),
    ("POST", "/api/ventas/00000000-0000-0000-0000-000000000000/devoluciones"),
])
def test_vendedor_no_entra_a_compras_gastos_ni_devoluciones(metodo, ruta, cabeceras_vendedor):
    datos = {"lineas": [{"detalle_id": "00000000-0000-0000-0000-000000000000", "cantidad": 1}]} if "dev" in ruta else {}
    assert cliente.request(metodo, ruta, headers=cabeceras_vendedor, json=datos).status_code == 403


def test_datos_del_negocio_y_avisos(cliente_reversible, cabeceras, dos_productos):
    cliente_tx, conexion = cliente_reversible
    datos = cliente_tx.patch("/api/negocio", headers=cabeceras, json={"meta_mensual": 5000, "telefono": " "}).json()
    assert datos["meta_mensual"] == 5000 and datos["telefono"] is None and datos["nombre"]
    assert cliente_tx.patch("/api/negocio", headers=cabeceras, json={"nombre": " "}).status_code == 422
    _vender(cliente_tx, cabeceras, (dos_productos[0], 10))
    avisos = cliente_tx.get("/api/avisos", headers=cabeceras).json()
    assert "agotado" in {a["tipo"] for a in avisos}


@pytest.mark.parametrize("tabla", ["pagos_venta", "movimientos_caja"])
def test_la_api_no_puede_alterar_los_cobros(tabla):
    with motor_base_datos.connect() as conexion:
        permisos = conexion.execute(text(
            f"SELECT has_table_privilege('{tabla}', 'UPDATE'), has_table_privilege('{tabla}', 'DELETE')")).one()
    assert tuple(permisos) == (False, False)


# ------------------------------------------------ Protecciones del servidor

def test_documentacion_de_la_api_apagada_por_defecto():
    from aplicacion.configuracion.configuracion_general import ConfiguracionGeneral

    assert ConfiguracionGeneral.model_fields["documentacion_api_habilitada"].default is False


@pytest.mark.parametrize("ruta", ["/login/login.html", "/api/salud"])
def test_respuestas_llevan_cabeceras_de_seguridad(ruta):
    cabeceras = cliente.get(ruta).headers
    politica = cabeceras["Content-Security-Policy"]
    assert "connect-src 'self'" in politica and "frame-ancestors 'self'" in politica
    # Sin 'unsafe-inline': el navegador no ejecuta código escrito dentro del HTML.
    assert "script-src 'self';" in politica and "'unsafe-inline'" not in politica.split("script-src")[1].split(";")[0]
    assert cabeceras["X-Content-Type-Options"] == "nosniff"
    assert cabeceras["X-Frame-Options"] == "SAMEORIGIN"


def test_datos_de_la_api_no_se_guardan_en_cache(cabeceras):
    assert cliente.get("/api/clientes", headers=cabeceras).headers["Cache-Control"] == "no-store"


def test_otros_sitios_no_pueden_llamar_a_la_api():
    respuesta = cliente.get("/api/salud", headers={"Origin": "https://sitio-ajeno.com"})
    assert "access-control-allow-origin" not in respuesta.headers


def test_el_frontend_no_tiene_codigo_dentro_del_html():
    """La política del navegador bloquea onclick="..." y <script> sin src: si
    alguno volviera a aparecer, ese botón dejaría de funcionar."""
    import re
    from pathlib import Path

    frontend = Path(__file__).resolve().parents[2] / "frontend"
    for archivo in [*frontend.rglob("*.html"), *(frontend / "scripts").glob("*.js")]:
        texto = archivo.read_text(encoding="utf-8")
        texto = re.sub(r"//.*", "", texto) if archivo.suffix == ".js" else texto
        assert not re.search(r"\son[a-z]+\s*=\s*[\"']", texto), archivo.name
        assert not re.search(r"<script(?![^>]*\bsrc=)[^>]*>", texto), archivo.name


# ------------------------------------- Clientes registrados desde Ventas (DNI)

def test_cliente_con_dni_se_reconoce_por_dni_o_celular(cliente_reversible, cabeceras):
    cliente_tx, _ = cliente_reversible
    creado = cliente_tx.post("/api/clientes", headers=cabeceras, json={
        "nombre": "Rosa Quispe", "dni": " 45678912 ", "telefono": "955 111 222"})
    assert creado.status_code == 201, creado.text
    assert creado.json()["dni"] == "45678912"

    for filtro in ("dni=45678912", "celular=955111222", "celular=%2B51%20955-111-222"):
        encontrados = cliente_tx.get(f"/api/clientes?{filtro}", headers=cabeceras).json()
        assert [c["nombre"] for c in encontrados] == ["Rosa Quispe"], filtro
    assert cliente_tx.get("/api/clientes?dni=11111111", headers=cabeceras).json() == []
    assert cliente_tx.get("/api/clientes?buscar=4567891", headers=cabeceras).json()[0]["dni"] == "45678912"


@pytest.mark.parametrize("dni", ["1234567", "123456789", "1234567A"])
def test_dni_debe_tener_ocho_digitos(cabeceras, dni):
    respuesta = cliente.post("/api/clientes", headers=cabeceras, json={"nombre": "X", "dni": dni})
    assert respuesta.status_code == 422


def test_dni_repetido_se_rechaza_con_un_mensaje_claro(cliente_reversible, cabeceras):
    cliente_tx, _ = cliente_reversible
    datos = {"nombre": "Primero", "dni": "70000001"}
    assert cliente_tx.post("/api/clientes", headers=cabeceras, json=datos).status_code == 201
    repetido = cliente_tx.post("/api/clientes", headers=cabeceras, json={**datos, "nombre": "Segundo"})
    assert repetido.status_code == 409 and "DNI" in repetido.json()["detail"]
    # Sin DNI se pueden registrar varios.
    for nombre in ("Sin DNI 1", "Sin DNI 2"):
        assert cliente_tx.post("/api/clientes", headers=cabeceras, json={"nombre": nombre, "dni": ""}).status_code == 201


def test_ventas_y_clientes_se_filtran_por_fecha(cliente_reversible, cabeceras, dos_productos):
    cliente_tx, conexion = cliente_reversible
    comprador = cliente_tx.post("/api/clientes", headers=cabeceras, json={"nombre": "Fecha pytest", "dni": "70000002"}).json()
    venta = _venta(cliente_tx, cabeceras, (dos_productos[0], 1), cliente_id=comprador["id"]).json()
    assert venta["cliente_dni"] == "70000002"
    # La venta pasa al 2 de enero de 2020 (hora local del negocio).
    conexion.execute(text("UPDATE ventas SET fecha = '2020-01-02 23:30' WHERE id = :id"), {"id": venta["id"]})

    def ids_ventas(consulta):
        return [v["id"] for v in cliente_tx.get(f"/api/ventas?{consulta}", headers=cabeceras).json()]

    assert ids_ventas("desde=2020-01-02&hasta=2020-01-02") == [venta["id"]]
    assert venta["id"] not in ids_ventas("desde=2020-01-03")
    assert venta["id"] not in ids_ventas("hasta=2020-01-01")
    assert venta["id"] in ids_ventas("buscar=70000002")
    assert cliente_tx.get("/api/ventas?desde=2020-01-05&hasta=2020-01-01", headers=cabeceras).status_code == 422

    def nombres_clientes(consulta):
        return [c["nombre"] for c in cliente_tx.get(f"/api/clientes?{consulta}", headers=cabeceras).json()]

    assert nombres_clientes("desde=2020-01-01&hasta=2020-01-31") == ["Fecha pytest"]
    assert "Fecha pytest" not in nombres_clientes("desde=2020-02-01")


# ------------------------------------------- Nombre por DNI (servicio externo)

@pytest.fixture
def servicio_dni(monkeypatch):
    """Simula apisperu.com: devuelve lo indicado y anota cada llamada."""
    import httpx
    from pydantic import SecretStr

    from aplicacion.configuracion.configuracion_general import obtener_configuracion
    from aplicacion.servicios import consulta_dni

    monkeypatch.setattr(obtener_configuracion(), "apisperu_token", SecretStr("token-pytest"))
    llamadas = []

    def responder(codigo=200, **contenido):
        def falso_get(url, **opciones):
            llamadas.append((url, opciones))
            if codigo is None:
                raise httpx.ConnectTimeout("sin internet")
            return httpx.Response(codigo, **contenido)

        monkeypatch.setattr(consulta_dni.httpx, "get", falso_get)
        return llamadas

    return responder


def _consultar_dni(cabeceras, dni="45678912"):
    return cliente.get(f"/api/clientes/consulta-dni/{dni}", headers=cabeceras)


def test_consulta_dni_devuelve_el_nombre_sin_exponer_el_token(cabeceras, servicio_dni):
    llamadas = servicio_dni(json={"dni": "45678912", "nombres": "ROSA  MARÍA", "apellidoPaterno": "QUISPE",
                                  "apellidoMaterno": "ÑAUPARI", "codVerifica": "1"})
    respuesta = _consultar_dni(cabeceras)
    assert respuesta.json() == {"estado": "encontrado", "nombre": "Rosa María Quispe Ñaupari"}
    url, opciones = llamadas[0]
    assert url.endswith("/dni/45678912") and "token-pytest" not in url
    assert opciones["headers"]["Authorization"] == "Bearer token-pytest"


@pytest.mark.parametrize("simulado, estado", [
    ({"json": {"success": False, "message": "No se encontraron resultados."}}, "no_encontrado"),
    ({"codigo": 401, "json": {"message": "Token inválido."}}, "no_disponible"),
    ({"codigo": 200, "text": "<html>"}, "no_disponible"),
    ({"codigo": None}, "no_disponible"),
])
def test_consulta_dni_nunca_falla_aunque_falle_el_servicio(cabeceras, servicio_dni, simulado, estado):
    servicio_dni(**simulado)
    respuesta = _consultar_dni(cabeceras)
    assert respuesta.status_code == 200
    assert respuesta.json() == {"estado": estado, "nombre": None}


def test_consulta_dni_sin_token_no_llama_al_servicio(cabeceras):
    assert _consultar_dni(cabeceras).json()["estado"] == "no_configurado"


def test_consulta_dni_exige_sesion_y_dni_valido(cabeceras):
    assert _consultar_dni({}).status_code == 401
    assert _consultar_dni(cabeceras, "1234567").status_code == 422


def test_consulta_dni_limita_las_consultas_por_usuario(cabeceras, servicio_dni):
    llamadas = servicio_dni(json={"success": False})
    for _ in range(31):
        ultima = _consultar_dni(cabeceras)
    assert ultima.json()["estado"] == "no_disponible" and len(llamadas) == 30
