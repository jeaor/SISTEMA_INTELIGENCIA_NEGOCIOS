# Sistema de Inteligencia de Negocios para Pequeñas y Medianas Empresas

Producto SaaS con backend en FastAPI y PostgreSQL, y frontend en HTML, Tailwind CSS y JavaScript.

**Estado:** etapa 2. Base de datos, autenticación y módulos de dashboard, ventas, inventario, clientes, análisis y reportes conectados a PostgreSQL.

La organización del código se explica en [documentacion/arquitectura.md](documentacion/arquitectura.md).

## Requisitos

- Python 3.13
- PostgreSQL instalado localmente, o Docker con Docker Compose
- Git

## Preparar el backend

Los comandos son para PowerShell, desde la raíz del proyecto.

```powershell
cd backend
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requisitos.txt
```

Si todavía no existe `.env`, créelo y escriba allí sus credenciales. Git ignora este archivo.

```powershell
Copy-Item .env.ejemplo .env
```

## Preparar PostgreSQL

Elija una de las dos opciones.

### Opción A: PostgreSQL instalado en Windows

Compruebe que el servicio esté activo y cree la base de datos una sola vez. Ajuste el número de versión de la ruta si es necesario.

```powershell
Get-Service *postgres*
& "C:\Program Files\PostgreSQL\19\bin\createdb.exe" -h localhost -p 5432 -U postgres sistema_inteligencia_negocios
```

### Opción B: Docker Compose

Desde la raíz del proyecto:

```powershell
docker compose --env-file backend/.env up -d
```

La base de datos se crea automáticamente. Si el puerto 5432 ya está ocupado por un PostgreSQL local, cambie antes `BASE_DATOS_PUERTO` en `backend/.env`, por ejemplo a `5433`.

### Crear las tablas y los datos de prueba

El script `backend/base_datos/esquema_inicial.sql` crea las tablas, índices y restricciones, y carga datos de prueba. Requiere PostgreSQL 18 o superior (usa `uuidv7()`). Se puede ejecutar varias veces, pero **borra los datos existentes** cada vez.

```powershell
& "C:\Program Files\PostgreSQL\19\bin\psql.exe" -h localhost -p 5432 -U postgres -d sistema_inteligencia_negocios -v ON_ERROR_STOP=1 -f backend\base_datos\esquema_inicial.sql
```

Después aplique las migraciones posteriores al esquema inicial (por ejemplo, la tabla del QR de Yape/Plin). Desde `backend`, con el entorno virtual activo:

```powershell
alembic -c migraciones/alembic.ini upgrade head
```

### Usuario de PostgreSQL para la API

La API no se conecta como `postgres`, sino con el rol `bi_aplicacion`, que solo puede leer y escribir datos (no puede borrar ni modificar tablas). Créelo una vez, con una contraseña larga, y póngala en `BASE_DATOS_CONTRASENA` de `backend/.env`. `BASE_DATOS_ADMIN_USUARIO` y `BASE_DATOS_ADMIN_CONTRASENA` guardan el usuario `postgres`, que solo usan las migraciones.

```powershell
& "C:\Program Files\PostgreSQL\19\bin\psql.exe" -h localhost -U postgres -d sistema_inteligencia_negocios -v ON_ERROR_STOP=1 -v contrasena=LA_CONTRASENA -f backend\base_datos\rol_aplicacion.sql
```

### Activar el administrador

El script SQL crea `admin@empresa.com` **sin contraseña utilizable**, para que no haya una contraseña conocida escrita en el código. Desde `backend`, con el entorno virtual activo:

```powershell
python crear_administrador.py --email admin@empresa.com            # pide la contraseña sin mostrarla
python crear_administrador.py --email admin@empresa.com --generar  # o genera una aleatoria
```

El mismo comando sirve para recuperar el acceso si se olvida la contraseña, o para convertir una cuenta existente en administradora.

### Cuentas de vendedores

El registro desde la pantalla de login está cerrado: el administrador crea las cuentas en **Configuración → Usuarios**. Para abrirlo, ponga `REGISTRO_PUBLICO_HABILITADO=true` en `backend/.env` y reinicie el servidor; cualquiera que llegue al login podrá entonces crear una cuenta y ver clientes y ventas.

### Copia de seguridad

El administrador la descarga en **Gestión → Copia de seguridad**, confirmando su contraseña. El servidor usa `pg_dump`, que se instala con PostgreSQL; si no lo encuentra, indique su ubicación en `RUTA_PG_DUMP` de `backend/.env`.

El archivo incluye datos de clientes y los hashes de las contraseñas: guárdelo en un lugar seguro. Para recuperarlo, créelo en una base **nueva**, sin tocar la actual:

```powershell
& "C:\Program Files\PostgreSQL\19\bin\createdb.exe" -h localhost -U postgres negocio_recuperado
& "C:\Program Files\PostgreSQL\19\bin\pg_restore.exe" -h localhost -U postgres --no-owner --exit-on-error -d negocio_recuperado respaldo_AAAA-MM-DD_HHMM.dump
```

Compruebe los datos, ponga `BASE_DATOS_NOMBRE=negocio_recuperado` en `backend/.env` y reinicie el servidor. En una computadora nueva, cree antes el rol `bi_aplicacion` (`CREATE ROLE bi_aplicacion;`) y después de restaurar ejecute `rol_aplicacion.sql` sobre la base recuperada. La copia no incluye `backend/.env`: guárdelo aparte.

### Límite de intentos

Tras 5 intentos fallidos de inicio de sesión con un mismo correo (o 20 desde un mismo equipo), el acceso se bloquea 15 minutos. El registro admite 5 cuentas por equipo cada hora. Los contadores viven en memoria: se reinician al reiniciar el servidor.

Al cambiar una contraseña se cierran todas las demás sesiones de esa cuenta.

`backend/.env` debe incluir `CLAVE_SECRETA`, una cadena larga y aleatoria con la que se firman las sesiones:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

### Nombre del cliente por DNI (opcional)

Para que Nueva Venta traiga el nombre al escribir un DNI no registrado, cree una cuenta en https://apisperu.com, ponga su token en `APISPERU_TOKEN` de `backend/.env` y reinicie el servidor. Para apagarlo, deje el valor vacío. El DNI consultado se envía a ese servicio externo.

## Ejecutar el backend

Desde `backend`, con el entorno virtual activo:

```powershell
python iniciar.py
```

- Sistema (frontend): http://127.0.0.1:8000/
- Estado de la conexión: http://127.0.0.1:8000/api/salud
- Swagger (http://127.0.0.1:8000/docs) y ReDoc (http://127.0.0.1:8000/redoc): apagados por defecto, porque muestran el mapa completo de la API. Para usarlos al programar, ponga `DOCUMENTACION_API_HABILITADA=true` en `backend/.env`. En un servidor publicado debe quedar en `false`.

El servidor escucha solo en `127.0.0.1`: ninguna otra computadora puede llegar a la API ni a la base de datos. Además, todas las rutas, salvo `/api/salud` y el inicio de sesión, exigen una sesión válida.

## Pruebas

Desde `backend`, con el entorno virtual activo:

```powershell
python -m pytest
```

Las pruebas **no tocan la base del negocio**. Cada vez que se ejecutan, borran y vuelven a crear una base aparte, `sistema_inteligencia_negocios_pruebas` (el nombre de `BASE_DATOS_NOMBRE` más `_pruebas`), con `esquema_inicial.sql`, todas las migraciones y los permisos de `rol_aplicacion.sql`. Por seguridad, se niegan a borrar una base cuyo nombre no termine en `_pruebas`.

Necesitan `BASE_DATOS_ADMIN_USUARIO` y `BASE_DATOS_ADMIN_CONTRASENA` en `backend/.env`, y el programa `psql` (viene con PostgreSQL; se busca en el PATH y en `C:\Program Files\PostgreSQL`). Para usar otro nombre, defina `BASE_DATOS_PRUEBAS_NOMBRE`.

## Migraciones

```powershell
alembic -c migraciones/alembic.ini current
alembic -c migraciones/alembic.ini revision --autogenerate -m "descripcion del cambio"
alembic -c migraciones/alembic.ini upgrade head
```

## Frontend

El backend sirve el frontend: con `python iniciar.py` en marcha, abra http://127.0.0.1:8000/. Así el navegador y la API comparten origen.

También funciona con Live Server de VS Code (puertos 5500 permitidos en `ORIGENES_PERMITIDOS`); en ese caso el frontend llama a la API en `http://127.0.0.1:8000`.

Si el backend o PostgreSQL no responden, las páginas muestran «No hay conexión a la Base de Datos».

Tailwind, Lucide, Chart.js y la fuente Inter están en `frontend/librerias`, sin CDN. Tailwind se genera en el navegador (`@tailwindcss/browser`): antes de publicar el sistema conviene compilarlo a un archivo `.css`.
