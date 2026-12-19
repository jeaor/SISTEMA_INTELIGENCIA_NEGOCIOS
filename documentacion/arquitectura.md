# Arquitectura del proyecto

El frontend y el backend están separados. El frontend consumirá el backend mediante solicitudes HTTP a una API REST.

## Flujo de una solicitud

```text
frontend -> api -> servicios -> repositorios -> PostgreSQL
```

- `api` recibe la solicitud, la valida con `esquemas` y llama a un servicio.
- `servicios` aplica las reglas de negocio, sin conocer detalles de HTTP.
- `repositorios` consulta y guarda `modelos` mediante SQLAlchemy.

## Backend

| Directorio | Responsabilidad |
| --- | --- |
| `aplicacion/api/` | Endpoints de la API |
| `aplicacion/configuracion/` | Variables de entorno y conexión a PostgreSQL |
| `aplicacion/modelos/` | Entidades de la base de datos |
| `aplicacion/esquemas/` | Validación de datos con Pydantic |
| `aplicacion/repositorios/` | Acceso a datos |
| `aplicacion/servicios/` | Lógica de negocio |
| `aplicacion/utilidades/` | Funciones auxiliares reutilizables |
| `base_datos/` | Script SQL del esquema inicial y los datos de prueba |
| `migraciones/` | Configuración de Alembic; las migraciones se guardan en `versiones/` |
| `pruebas/` | Pruebas automatizadas |
| `archivos/` | Archivos importados y reportes generados, excluidos de Git |

## Frontend

| Directorio | Responsabilidad |
| --- | --- |
| `paginas/` | Páginas HTML del sistema |
| `componentes/` | Elementos reutilizables |
| `estilos/` | Estilos personalizados |
| `scripts/` | `api.js` (sesión, llamadas a la API y utilidades comunes) y un archivo por página |
| `imagenes/` | Recursos gráficos |

## Nomenclatura

El código propio, las tablas y las columnas se nombran en español, sin abreviaturas innecesarias. Se conservan los nombres que exigen las herramientas, como `env.py`, `upgrade()`, `model_config` o el prefijo `test_` de pytest.

Cada entidad nueva debe heredar de `ModeloBase` e importarse en `aplicacion/modelos/__init__.py` para que Alembic la detecte.

## Base de datos

El esquema inicial se crea con `backend/base_datos/esquema_inicial.sql`. Los modelos de `aplicacion/modelos/` lo reflejan exactamente; `alembic -c migraciones/alembic.ini check` debe responder «No new upgrade operations detected». Los cambios posteriores al esquema se hacen con migraciones de Alembic.

Decisiones principales:

- Claves primarias UUID v7: no se pueden adivinar desde las URL de la API y se insertan en orden, como un SERIAL.
- Las ventas no se borran: se anulan, y la anulación devuelve el stock.
- El precio y el total de una venta los calcula el servidor; el navegador solo envía productos y cantidades.
- El stock solo cambia a través de `servicios/inventario.py`, que anota cada cambio en `movimientos_stock` (cantidad, motivo y usuario) en la misma transacción. La API no tiene permiso para modificar ni borrar ese historial.
- Cada línea de venta guarda el costo del momento (`costo_unitario`). Un costo sin registrar es `NULL`, no 0, y esas ventas se informan aparte en lugar de contarse como ganancia. Solo el administrador recibe costos y ganancias.
- Las filas de productos se bloquean (`SELECT ... FOR UPDATE`) al vender, para que dos ventas simultáneas no vendan el mismo stock.

## Autenticación

`POST /api/autenticacion/iniciar-sesion` verifica la contraseña (bcrypt) y devuelve un token JWT firmado con `CLAVE_SECRETA`. El frontend lo guarda en `sessionStorage` y lo envía en la cabecera `Authorization: Bearer`. El token lleva una huella de la contraseña guardada: al cambiarla, los tokens anteriores dejan de valer. Todos los endpoints, salvo `/api/salud`, el inicio de sesión y el registro (cerrado por defecto), lo exigen.

## Caja, cobros, compras y gastos (migración 0005)

- **Cobros** (`pagos_venta`): cada venta al contado guarda un cobro por su total; una venta al crédito queda `pendiente` hasta que sus abonos lo cubren. Los reembolsos son cobros negativos. Saldo = total − suma de cobros.
- **Descuento**: se reparte entre las líneas (`detalle_ventas.descuento`) para que las devoluciones y la ganancia salgan exactas. El límite de los vendedores está en `negocio.descuento_vendedor`.
- **Devolución parcial**: solo el administrador. Baja `ventas.total`, regresa el stock y reembolsa únicamente lo cobrado de más. Si se devuelve todo, se anula la venta.
- **Caja** (`cajas`, `movimientos_caja`): un turno abierto por persona. Esperado = inicial + cobros en efectivo − reembolsos + ingresos − retiros. Sin caja abierta se puede vender, pero ese efectivo no pertenece a ningún turno.
- **Compras**: suman stock y dejan como costo del producto el de la última compra. **Gastos**: se restan de la ganancia bruta en Análisis. Ambos son solo para el administrador.
- `pagos_venta`, `movimientos_caja` y `movimientos_stock` son de solo inserción para el rol `bi_aplicacion`.
- `frontend/librerias` contiene Tailwind, Lucide, Chart.js y la fuente Inter: no se usa ningún CDN.

## Clientes (migración 0006)

- Los clientes se registran **en Ventas**, al cobrar: se busca a quien compra por su DNI (8 dígitos) o su celular (9 dígitos, con o sin +51) y, si no existe, se registra ahí mismo. Sin datos, la venta es para «Público general». La página Clientes no crea clientes: muestra su historial y sus deudas, y permite corregir sus datos.
- Si el DNI no está registrado, `GET /api/clientes/consulta-dni/{dni}` propone el nombre con el servicio externo apisperu.com (`servicios/consulta_dni.py`). Lo consulta el servidor, con `APISPERU_TOKEN` de `backend/.env`; sin token, sin internet o sin cupo, el nombre se escribe a mano. Solo se envía el DNI, y cada usuario puede hacer 30 consultas cada 10 minutos.
- `clientes.dni` es opcional y único (`^[0-9]{8}$`); el celular no es único, porque varias personas pueden compartirlo, y entonces Ventas pide elegir.
- `GET /api/clientes` acepta `dni` y `celular` (búsqueda exacta) y `desde`/`hasta` (clientes que compraron en esas fechas). `GET /api/ventas` acepta `desde`/`hasta` (días locales, ambos incluidos), y `buscar` también encuentra por DNI o celular.
