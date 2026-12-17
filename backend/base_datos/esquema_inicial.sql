-- =============================================================================
-- Sistema de Inteligencia de Negocios para PYMES
-- Esquema inicial (DDL) y datos de prueba (SEED) para PostgreSQL 18 o superior.
--
-- Ejecución (desde la raíz del proyecto):
--   psql -h localhost -p 5432 -U postgres -d sistema_inteligencia_negocios ^
--        -v ON_ERROR_STOP=1 -f backend/base_datos/esquema_inicial.sql
--
-- El script es idempotente: borra y vuelve a crear todas las tablas, por lo que
-- puede ejecutarse varias veces. ATENCIÓN: también borra los datos existentes.
--
-- Después de ejecutarlo, aplique las migraciones posteriores (desde backend):
--   alembic -c migraciones/alembic.ini upgrade head
-- =============================================================================
--
-- DECISIÓN: CLAVES PRIMARIAS UUID (versión 7) EN LUGAR DE SERIAL
-- -----------------------------------------------------------------------------
-- * Seguridad en un SaaS: los identificadores viajan en las URL de la API
--   (/api/clientes/{id}). Con SERIAL (1, 2, 3...) cualquiera puede adivinar
--   registros ajenos y estimar el volumen de ventas del negocio. Un UUID no es
--   enumerable.
-- * Escalabilidad: los UUID se pueden generar en cualquier nodo o en el cliente
--   sin coordinar una secuencia, y permiten fusionar datos de varias empresas
--   (multi-tenant) o importar lotes sin choques de claves.
-- * Rendimiento: uuidv7() (nativo desde PostgreSQL 18) empieza con una marca de
--   tiempo, así que los valores nuevos se insertan al final del índice B-tree,
--   igual que un SERIAL. Se evita la fragmentación que causa el UUID v4
--   aleatorio. El costo es de 16 bytes por clave frente a 4 u 8: aceptable.
--
-- CONVENCIONES
-- -----------------------------------------------------------------------------
-- * Fechas en TIMESTAMP WITH TIME ZONE: PostgreSQL las guarda en UTC y las
--   convierte a la zona horaria de cada sesión (America/Lima en la API).
-- * Dinero en NUMERIC(10,2): exacto, sin los errores de redondeo de FLOAT.
-- * Correos en minúsculas (CHECK): así la restricción UNIQUE es, en la
--   práctica, insensible a mayúsculas.
-- * Los nombres de restricciones e índices siguen la convención declarada en
--   backend/aplicacion/modelos/modelo_base.py, para que Alembic los reconozca.
-- =============================================================================

BEGIN;

-- -----------------------------------------------------------------------------
-- Limpieza previa: orden inverso a las dependencias. CASCADE elimina también
-- vistas o claves foráneas que otras tablas pudieran tener hacia estas.
-- -----------------------------------------------------------------------------
-- Tablas creadas después por migraciones de Alembic. Se borran también, junto
-- con el registro de migraciones, para que "alembic upgrade head" las vuelva a
-- crear sobre este esquema recién cargado.
DROP TABLE IF EXISTS gastos CASCADE;
DROP TABLE IF EXISTS detalle_compras CASCADE;
DROP TABLE IF EXISTS compras CASCADE;
DROP TABLE IF EXISTS proveedores CASCADE;
DROP TABLE IF EXISTS pagos_venta CASCADE;
DROP TABLE IF EXISTS movimientos_caja CASCADE;
DROP TABLE IF EXISTS cajas CASCADE;
DROP TABLE IF EXISTS negocio CASCADE;
DROP TABLE IF EXISTS movimientos_stock CASCADE;
DROP TABLE IF EXISTS qr_pagos        CASCADE;
DROP TABLE IF EXISTS alembic_version CASCADE;

DROP TABLE IF EXISTS detalle_ventas CASCADE;
DROP TABLE IF EXISTS ventas         CASCADE;
DROP TABLE IF EXISTS productos      CASCADE;
DROP TABLE IF EXISTS categorias     CASCADE;
DROP TABLE IF EXISTS clientes       CASCADE;
DROP TABLE IF EXISTS usuarios       CASCADE;


-- =============================================================================
-- TABLA: usuarios
-- Personas que inician sesión en el sistema (dueño del negocio, vendedores).
-- Nunca se guarda la contraseña en texto plano, solo su hash bcrypt.
-- =============================================================================
CREATE TABLE usuarios (
    id            UUID         NOT NULL DEFAULT uuidv7(),
    nombre        VARCHAR(100) NOT NULL,
    email         VARCHAR(150) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    -- Lista cerrada de roles para que la autorización no dependa de texto libre.
    rol           VARCHAR(20)  NOT NULL DEFAULT 'admin',
    created_at    TIMESTAMPTZ  NOT NULL DEFAULT now(),

    CONSTRAINT primaria_usuarios PRIMARY KEY (id),
    CONSTRAINT unico_usuarios_email UNIQUE (email),
    CONSTRAINT verificacion_usuarios_rol_valido
        CHECK (rol IN ('admin', 'vendedor')),
    CONSTRAINT verificacion_usuarios_email_minusculas
        CHECK (email = lower(email)),
    CONSTRAINT verificacion_usuarios_nombre_no_vacio
        CHECK (btrim(nombre) <> '')
);

COMMENT ON TABLE  usuarios IS 'Usuarios con acceso al sistema.';
COMMENT ON COLUMN usuarios.password_hash IS 'Hash bcrypt; nunca la contraseña en texto plano.';


-- =============================================================================
-- TABLA: clientes
-- Compradores del negocio. El email es opcional (muchos clientes de una PYME
-- solo dejan su teléfono), pero si existe no puede repetirse. UNIQUE admite
-- varios NULL, que es justo lo que se necesita.
-- =============================================================================
CREATE TABLE clientes (
    id         UUID         NOT NULL DEFAULT uuidv7(),
    nombre     VARCHAR(150) NOT NULL,
    email      VARCHAR(150),
    telefono   VARCHAR(20),
    created_at TIMESTAMPTZ  NOT NULL DEFAULT now(),

    CONSTRAINT primaria_clientes PRIMARY KEY (id),
    CONSTRAINT unico_clientes_email UNIQUE (email),
    CONSTRAINT verificacion_clientes_email_minusculas
        CHECK (email = lower(email)),
    CONSTRAINT verificacion_clientes_nombre_no_vacio
        CHECK (btrim(nombre) <> '')
);

COMMENT ON TABLE clientes IS 'Cartera de clientes del negocio.';


-- =============================================================================
-- TABLA: categorias
-- Catálogo para agrupar productos y analizar ventas por rubro.
-- =============================================================================
CREATE TABLE categorias (
    id     UUID         NOT NULL DEFAULT uuidv7(),
    nombre VARCHAR(100) NOT NULL,

    CONSTRAINT primaria_categorias PRIMARY KEY (id),
    CONSTRAINT unico_categorias_nombre UNIQUE (nombre),
    CONSTRAINT verificacion_categorias_nombre_no_vacio
        CHECK (btrim(nombre) <> '')
);

COMMENT ON TABLE categorias IS 'Categorías de productos.';


-- =============================================================================
-- TABLA: productos
-- Inventario. El stock nunca puede ser negativo: si una venta intentara dejarlo
-- por debajo de cero, la base de datos la rechaza aunque falle la validación
-- de la aplicación.
-- =============================================================================
CREATE TABLE productos (
    id           UUID          NOT NULL DEFAULT uuidv7(),
    sku          VARCHAR(50)   NOT NULL,
    nombre       VARCHAR(150)  NOT NULL,
    descripcion  TEXT,
    precio       NUMERIC(10,2) NOT NULL,
    stock        INTEGER       NOT NULL DEFAULT 0,
    -- Umbral para las alertas de reabastecimiento.
    stock_minimo INTEGER       NOT NULL DEFAULT 5,
    -- Opcional: un producto puede existir sin categoría asignada.
    categoria_id UUID,

    CONSTRAINT primaria_productos PRIMARY KEY (id),
    CONSTRAINT unico_productos_sku UNIQUE (sku),
    CONSTRAINT verificacion_productos_precio_positivo   CHECK (precio > 0),
    CONSTRAINT verificacion_productos_stock_no_negativo CHECK (stock >= 0),
    CONSTRAINT verificacion_productos_stock_minimo_no_negativo
        CHECK (stock_minimo >= 0),
    CONSTRAINT verificacion_productos_nombre_no_vacio
        CHECK (btrim(nombre) <> ''),
    -- RESTRICT: no se puede borrar una categoría que todavía tiene productos.
    -- Con CASCADE se borrarían productos con historial de ventas.
    CONSTRAINT foranea_productos_categoria_id
        FOREIGN KEY (categoria_id) REFERENCES categorias (id)
        ON DELETE RESTRICT
);

COMMENT ON TABLE  productos IS 'Catálogo de productos e inventario.';
COMMENT ON COLUMN productos.stock_minimo IS 'Por debajo o igual a este valor se genera alerta de stock bajo.';


-- =============================================================================
-- TABLA: ventas
-- Cabecera de cada transacción. El total se guarda (desnormalizado) para que
-- los reportes y KPIs no tengan que sumar el detalle en cada consulta.
-- =============================================================================
CREATE TABLE ventas (
    id          UUID          NOT NULL DEFAULT uuidv7(),
    -- NULL = venta a "público general" (cliente no registrado), algo habitual
    -- en una bodega o tienda.
    cliente_id  UUID,
    usuario_id  UUID          NOT NULL,
    fecha       TIMESTAMPTZ   NOT NULL DEFAULT now(),
    metodo_pago VARCHAR(50)   NOT NULL,
    total       NUMERIC(10,2) NOT NULL,
    -- Las ventas no se borran: se anulan, para conservar la trazabilidad.
    estado      VARCHAR(20)   NOT NULL DEFAULT 'completado',

    CONSTRAINT primaria_ventas PRIMARY KEY (id),
    CONSTRAINT verificacion_ventas_metodo_pago_valido
        CHECK (metodo_pago IN ('efectivo', 'tarjeta', 'transferencia', 'yape_plin')),
    CONSTRAINT verificacion_ventas_total_no_negativo CHECK (total >= 0),
    CONSTRAINT verificacion_ventas_estado_valido
        CHECK (estado IN ('completado', 'pendiente', 'anulado')),
    -- RESTRICT en ambas: borrar un cliente o un usuario no debe hacer
    -- desaparecer ventas, que son registros contables.
    CONSTRAINT foranea_ventas_cliente_id
        FOREIGN KEY (cliente_id) REFERENCES clientes (id)
        ON DELETE RESTRICT,
    CONSTRAINT foranea_ventas_usuario_id
        FOREIGN KEY (usuario_id) REFERENCES usuarios (id)
        ON DELETE RESTRICT
);

COMMENT ON TABLE  ventas IS 'Cabecera de las ventas.';
COMMENT ON COLUMN ventas.cliente_id IS 'NULL cuando la venta es a público general.';
COMMENT ON COLUMN ventas.total IS 'Suma de detalle_ventas.subtotal; la calcula la API.';


-- =============================================================================
-- TABLA: detalle_ventas
-- Líneas de cada venta. precio_unitario guarda el precio del momento de la
-- venta: si el producto cambia de precio después, el historial no se altera.
-- =============================================================================
CREATE TABLE detalle_ventas (
    id              UUID          NOT NULL DEFAULT uuidv7(),
    venta_id        UUID          NOT NULL,
    producto_id     UUID          NOT NULL,
    cantidad        INTEGER       NOT NULL,
    precio_unitario NUMERIC(10,2) NOT NULL,
    subtotal        NUMERIC(10,2) NOT NULL,

    CONSTRAINT primaria_detalle_ventas PRIMARY KEY (id),
    -- Un producto aparece una sola vez por venta (se suma la cantidad).
    -- Este índice único también acelera la búsqueda del detalle por venta_id.
    CONSTRAINT unico_detalle_ventas_venta_id_producto_id
        UNIQUE (venta_id, producto_id),
    CONSTRAINT verificacion_detalle_ventas_cantidad_positiva CHECK (cantidad > 0),
    CONSTRAINT verificacion_detalle_ventas_precio_unitario_no_negativo
        CHECK (precio_unitario >= 0),
    -- Coherencia aritmética garantizada por la base de datos.
    CONSTRAINT verificacion_detalle_ventas_subtotal_correcto
        CHECK (subtotal = cantidad * precio_unitario),
    -- CASCADE: el detalle no tiene sentido sin su cabecera.
    CONSTRAINT foranea_detalle_ventas_venta_id
        FOREIGN KEY (venta_id) REFERENCES ventas (id)
        ON DELETE CASCADE,
    -- RESTRICT: un producto que ya se vendió no puede eliminarse.
    CONSTRAINT foranea_detalle_ventas_producto_id
        FOREIGN KEY (producto_id) REFERENCES productos (id)
        ON DELETE RESTRICT
);

COMMENT ON TABLE detalle_ventas IS 'Productos incluidos en cada venta.';


-- =============================================================================
-- ÍNDICES
-- Las restricciones UNIQUE ya crean índices sobre usuarios.email,
-- clientes.email, categorias.nombre y productos.sku. PostgreSQL NO indexa
-- automáticamente las claves foráneas, por eso se crean aquí.
-- =============================================================================

-- Reportes y KPIs filtran casi siempre por rango de fechas y ordenan por fecha.
CREATE INDEX indice_ventas_fecha ON ventas (fecha DESC);

-- Historial de compras de un cliente / ventas registradas por un usuario.
CREATE INDEX indice_ventas_cliente_id ON ventas (cliente_id);
CREATE INDEX indice_ventas_usuario_id ON ventas (usuario_id);

-- Ranking de productos más vendidos y verificación del RESTRICT al borrar.
CREATE INDEX indice_detalle_ventas_producto_id ON detalle_ventas (producto_id);

-- Filtro de inventario por categoría y verificación del RESTRICT al borrar.
CREATE INDEX indice_productos_categoria_id ON productos (categoria_id);

-- Índice parcial: solo contiene los productos en alerta de stock, así que es
-- muy pequeño y hace instantánea la consulta de reabastecimiento.
CREATE INDEX indice_productos_stock_bajo
    ON productos (stock)
    WHERE stock <= stock_minimo;

-- Nota: las búsquedas parciales (ILIKE '%texto%') por nombre no usan índices
-- B-tree. Con miles de registros conviene activar pg_trgm:
--   CREATE EXTENSION IF NOT EXISTS pg_trgm;
--   CREATE INDEX indice_clientes_nombre_trgm
--       ON clientes USING gin (nombre gin_trgm_ops);


-- =============================================================================
-- DATOS DE PRUEBA (SEED)
-- Usuario administrador: admin@empresa.com, SIN contraseña utilizable.
-- El valor de password_hash es ficticio a propósito: no es un hash bcrypt
-- válido, así que nadie puede iniciar sesión con él. Una contraseña escrita
-- en este archivo sería pública para cualquiera que lo lea. Para activarlo,
-- después de cargar el script ejecute (desde backend):
--   python crear_administrador.py --email admin@empresa.com
-- =============================================================================

INSERT INTO usuarios (nombre, email, password_hash, rol) VALUES
    ('Administrador', 'admin@empresa.com',
     '!sin-contrasena: ejecute crear_administrador.py', 'admin');

INSERT INTO categorias (nombre) VALUES
    ('Bebidas'),
    ('Alimentos'),
    ('Limpieza');

-- Los stocks incluyen un producto con stock bajo (Aceite) y uno agotado
-- (Detergente) para que las alertas del inventario tengan algo que mostrar.
INSERT INTO productos (sku, nombre, descripcion, precio, stock, stock_minimo, categoria_id)
SELECT p.sku, p.nombre, p.descripcion, p.precio, p.stock, p.stock_minimo, c.id
FROM (VALUES
    ('BEB-001', 'Agua Mineral 600ml', 'Botella de agua sin gas',      2.50, 118, 24, 'Bebidas'),
    ('BEB-002', 'Gaseosa 1.5L',       'Bebida gasificada sabor cola', 7.50,  40, 12, 'Bebidas'),
    ('ALI-001', 'Arroz Extra 5kg',    'Bolsa de arroz superior',     24.90,  29, 10, 'Alimentos'),
    ('ALI-002', 'Aceite Vegetal 1L',  'Aceite de girasol',           11.90,   3,  5, 'Alimentos'),
    ('LIM-001', 'Detergente 1kg',     'Detergente en polvo',         15.90,   0,  5, 'Limpieza')
) AS p (sku, nombre, descripcion, precio, stock, stock_minimo, categoria)
JOIN categorias c ON c.nombre = p.categoria;

INSERT INTO clientes (nombre, email, telefono) VALUES
    ('María Quispe Huamán', 'maria.quispe@correo.pe', '+51 987 654 321'),
    ('Comercial Los Andes SAC', 'compras@losandes.pe', '+51 01 456 7890');

-- Una venta con dos líneas: 2 x Agua (5.00) + 1 x Arroz (24.90) = 29.90.
-- Las CTE encadenan la cabecera y su detalle en una sola sentencia, usando el
-- id generado por la base de datos sin conocerlo de antemano.
WITH nueva_venta AS (
    INSERT INTO ventas (cliente_id, usuario_id, metodo_pago, total, estado)
    VALUES (
        (SELECT id FROM clientes WHERE email = 'maria.quispe@correo.pe'),
        (SELECT id FROM usuarios WHERE email = 'admin@empresa.com'),
        'yape_plin',
        29.90,
        'completado'
    )
    RETURNING id
)
INSERT INTO detalle_ventas (venta_id, producto_id, cantidad, precio_unitario, subtotal)
SELECT nv.id, p.id, l.cantidad, p.precio, l.cantidad * p.precio
FROM nueva_venta nv
CROSS JOIN (VALUES ('BEB-001', 2), ('ALI-001', 1)) AS l (sku, cantidad)
JOIN productos p ON p.sku = l.sku;

COMMIT;
