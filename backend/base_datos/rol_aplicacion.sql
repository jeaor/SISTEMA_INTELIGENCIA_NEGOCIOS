-- =============================================================================
-- Rol de PostgreSQL con privilegios mínimos para la API.
--
-- La API se conecta con este rol, no con "postgres". Solo puede leer y escribir
-- datos en las tablas del sistema: no puede borrar ni modificar tablas, crear
-- objetos, ni acceder a otras bases. Si alguien llegara a ejecutar SQL a través
-- de la API, el daño queda limitado a eso.
--
-- El usuario "postgres" (dueño de las tablas) se reserva para las migraciones
-- de Alembic y el script esquema_inicial.sql.
--
-- Ejecución, como postgres y una sola vez (idempotente; también sirve para
-- cambiar la contraseña):
--   psql -h localhost -U postgres -d sistema_inteligencia_negocios ^
--        -v ON_ERROR_STOP=1 -v contrasena=LA_CONTRASENA ^
--        -f backend/base_datos/rol_aplicacion.sql
-- =============================================================================

\if :{?contrasena}
\else
    \echo 'Falta la contraseña: agregue -v contrasena=...'
    \quit 1
\endif

-- Crear el rol si no existe (CREATE ROLE no admite IF NOT EXISTS).
SELECT 'CREATE ROLE bi_aplicacion LOGIN'
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'bi_aplicacion')
\gexec

-- Sin privilegios especiales y con la contraseña indicada.
ALTER ROLE bi_aplicacion
    LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS
    CONNECTION LIMIT 50
    PASSWORD :'contrasena';

-- Conectarse a esta base y ver el esquema public, sin crear nada en él.
SELECT format('GRANT CONNECT ON DATABASE %I TO bi_aplicacion', current_database())
\gexec
GRANT USAGE ON SCHEMA public TO bi_aplicacion;
REVOKE CREATE ON SCHEMA public FROM bi_aplicacion;

-- Leer y escribir datos en las tablas actuales...
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO bi_aplicacion;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO bi_aplicacion;

-- ...y en las que postgres cree después (migraciones o al volver a ejecutar
-- esquema_inicial.sql), sin tener que repetir este script.
ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA public
    GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO bi_aplicacion;
ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA public
    GRANT USAGE, SELECT ON SEQUENCES TO bi_aplicacion;

-- Historial de stock, cobros y movimientos de caja son de solo inserción: la
-- API no puede alterarlos.
SELECT format('REVOKE UPDATE, DELETE ON %I FROM bi_aplicacion', tabla)
FROM unnest(ARRAY['movimientos_stock', 'pagos_venta', 'movimientos_caja']) AS tabla
WHERE to_regclass('public.' || tabla) IS NOT NULL
\gexec
SELECT format('REVOKE DELETE ON %I FROM bi_aplicacion', tabla)
FROM unnest(ARRAY['cajas', 'negocio']) AS tabla
WHERE to_regclass('public.' || tabla) IS NOT NULL
\gexec

-- La tabla interna de Alembic: solo lectura, para incluirla en las copias de seguridad.
SELECT 'REVOKE ALL ON alembic_version FROM bi_aplicacion; GRANT SELECT ON alembic_version TO bi_aplicacion'
WHERE to_regclass('public.alembic_version') IS NOT NULL
\gexec
