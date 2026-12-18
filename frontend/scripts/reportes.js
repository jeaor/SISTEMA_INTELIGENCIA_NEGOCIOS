// scripts/reportes.js
// Genera los reportes con datos reales de la API:
//  - "Excel": archivo CSV que Excel abre directamente.
//  - "PDF": documento imprimible; el navegador permite "Guardar como PDF".

lucide.createIcons();

// Cada reporte define cómo obtener sus filas y qué columnas mostrar.
const REPORTES = {
    Ventas: async () => ({
        filas: await BI.apiTodo('/ventas'),
        columnas: [
            { titulo: 'Código', valor: (v) => v.codigo },
            { titulo: 'Fecha', valor: (v) => BI.fecha(v.fecha) },
            { titulo: 'Cliente', valor: (v) => v.cliente || 'Público general' },
            { titulo: 'DNI', valor: (v) => v.cliente_dni || '' },
            { titulo: 'Método de pago', valor: (v) => BI.metodoPago(v.metodo_pago) },
            { titulo: 'Estado', valor: (v) => v.estado },
            { titulo: 'Descuento (S/)', valor: (v) => v.descuento.toFixed(2), numero: true },
            { titulo: 'Total (S/)', valor: (v) => v.total.toFixed(2), numero: true },
        ],
        total: (filas) => filas.filter((v) => v.estado !== 'anulado').reduce((s, v) => s + v.total, 0),
    }),
    'Cuentas por Cobrar': async () => ({
        filas: await BI.apiTodo('/ventas', { estado: 'pendiente' }),
        columnas: [
            { titulo: 'Cliente', valor: (v) => v.cliente || 'Público general' },
            { titulo: 'DNI', valor: (v) => v.cliente_dni || '' },
            { titulo: 'Celular', valor: (v) => v.cliente_telefono || '' },
            { titulo: 'Venta', valor: (v) => v.codigo },
            { titulo: 'Fecha', valor: (v) => BI.fecha(v.fecha, false) },
            { titulo: 'Días', valor: (v) => Math.floor((Date.now() - new Date(v.fecha)) / 86400000), numero: true },
            { titulo: 'Total (S/)', valor: (v) => v.total.toFixed(2), numero: true },
            { titulo: 'Pagado (S/)', valor: (v) => v.pagado.toFixed(2), numero: true },
            { titulo: 'Debe (S/)', valor: (v) => v.saldo.toFixed(2), numero: true },
        ],
        total: (filas) => filas.reduce((s, v) => s + v.saldo, 0),
    }),
    Clientes: async () => ({
        filas: await BI.apiTodo('/clientes'),
        columnas: [
            { titulo: 'Nombre', valor: (c) => c.nombre },
            { titulo: 'DNI', valor: (c) => c.dni || '' },
            { titulo: 'Celular', valor: (c) => c.telefono || '' },
            { titulo: 'Email', valor: (c) => c.email || '' },
            { titulo: 'Compras', valor: (c) => c.compras, numero: true },
            { titulo: 'Última compra', valor: (c) => (c.ultima_compra ? BI.fecha(c.ultima_compra, false) : '') },
            { titulo: 'Total gastado (S/)', valor: (c) => c.total_gastado.toFixed(2), numero: true },
        ],
        total: (filas) => filas.reduce((s, c) => s + c.total_gastado, 0),
    }),
    Inventario: async () => ({
        filas: await BI.apiTodo('/productos'),
        columnas: [
            { titulo: 'SKU', valor: (p) => p.sku },
            { titulo: 'Producto', valor: (p) => p.nombre },
            { titulo: 'Categoría', valor: (p) => p.categoria?.nombre || '' },
            { titulo: 'Stock', valor: (p) => p.stock, numero: true },
            { titulo: 'Precio (S/)', valor: (p) => p.precio.toFixed(2), numero: true },
            ...(BI.esAdmin() ? [{ titulo: 'Costo (S/)', valor: (p) => p.costo?.toFixed(2) ?? '', numero: true }] : []),
            { titulo: 'Valor (S/)', valor: (p) => (p.precio * p.stock).toFixed(2), numero: true },
        ],
        total: (filas) => filas.reduce((s, p) => s + p.precio * p.stock, 0),
    }),
    'Análisis Financiero': async () => {
        const analisis = await BI.api('/analisis?periodo=mensual');
        return {
            filas: analisis.serie,
            columnas: [
                { titulo: 'Mes', valor: (p) => BI.fechaCorta(p.etiqueta, { month: 'long', year: 'numeric' }) },
                { titulo: 'Ingresos (S/)', valor: (p) => p.total.toFixed(2), numero: true },
                ...(BI.esAdmin() ? [{ titulo: 'Ganancia (S/)', valor: (p) => p.ganancia?.toFixed(2) ?? '', numero: true }] : []),
            ],
            total: () => analisis.ventas_periodo,
            notas: [
                `Transacciones: ${BI.numero(analisis.transacciones)}`,
                `Ticket promedio: ${BI.moneda(analisis.ticket_promedio)}`,
                `Producto más vendido: ${analisis.producto_top || '—'}`,
                ...(BI.esAdmin() ? [
                    `Ganancia bruta: ${analisis.ganancia === null ? 'sin costos registrados' : BI.moneda(analisis.ganancia)}`,
                    `Gastos: ${BI.moneda(analisis.gastos)}`,
                    `Ganancia final (bruta menos gastos): ${analisis.ganancia_neta === null ? 'sin costos registrados' : BI.moneda(analisis.ganancia_neta)}`,
                    `Ventas sin costo registrado (no incluidas en la ganancia): ${BI.moneda(analisis.ingresos_sin_costo)}`,
                ] : []),
            ],
        };
    },
};

async function generarReporte(tipo, formato) {
    let reporte;
    try {
        reporte = await REPORTES[tipo]();
    } catch (error) {
        BI.avisar(`No se pudo generar el reporte de ${tipo}.\n\n${BI.mensajeCarga(error).titulo}`);
        return;
    }
    if (!reporte.filas.length) {
        BI.avisar(`El reporte de ${tipo} no tiene datos todavía.`);
        return;
    }
    const archivo = `reporte_${tipo.toLowerCase().replace(/\s+/g, '_').normalize('NFD').replace(/[̀-ͯ]/g, '')}_${BI.hoy()}`;
    if (formato === 'Excel') {
        BI.descargarCsv(`${archivo}.csv`, reporte.columnas, reporte.filas);
    } else {
        abrirImprimible(tipo, archivo, reporte);
    }
}

function abrirImprimible(tipo, archivo, { filas, columnas, total, notas = [] }) {
    const ventana = window.open('', '_blank');
    if (!ventana) {
        BI.avisar('El navegador bloqueó la ventana del reporte. Permite las ventanas emergentes para este sitio.');
        return;
    }
    const e = BI.escapar;
    const cabecera = columnas.map((c) => `<th class="${c.numero ? 'num' : ''}">${e(c.titulo)}</th>`).join('');
    const cuerpo = filas.map((f) => `<tr>${columnas.map((c) =>
        `<td class="${c.numero ? 'num' : ''}">${e(c.valor(f))}</td>`).join('')}</tr>`).join('');

    ventana.document.write(`<!DOCTYPE html><html lang="es"><head><meta charset="UTF-8">
        <title>${e(archivo)}</title>
        <style>
            body { font-family: Inter, Arial, sans-serif; color: #1e293b; margin: 32px; font-size: 12px; }
            h1 { font-size: 20px; margin: 0 0 4px; } p { color: #64748b; margin: 0 0 16px; }
            table { width: 100%; border-collapse: collapse; }
            th { text-align: left; background: #f1f5f9; color: #475569; padding: 8px; }
            td { padding: 6px 8px; border-bottom: 1px solid #e2e8f0; }
            .num { text-align: right; } .total { margin-top: 16px; font-size: 14px; font-weight: bold; text-align: right; }
            ul { color: #475569; padding-left: 18px; }
        </style></head><body>
        <h1>Reporte de ${e(tipo)}</h1>
        <p>Business BI · Generado el ${e(new Date().toLocaleString('es-PE'))} · ${filas.length} registros</p>
        ${notas.length ? `<ul>${notas.map((n) => `<li>${e(n)}</li>`).join('')}</ul>` : ''}
        <table><thead><tr>${cabecera}</tr></thead><tbody>${cuerpo}</tbody></table>
        <p class="total">Total: ${e(BI.moneda(total(filas)))}</p>
        </body></html>`);
    ventana.document.close();
    ventana.focus();
    ventana.print();
}

// Indica si la base de datos responde, en lugar del aviso fijo de "modo demostración".
async function comprobarConexion() {
    const aviso = document.getElementById('estadoConexion');
    let conectado = true;
    try {
        await BI.api('/salud');
    } catch {
        conectado = false;
    }
    aviso.className = `mb-6 px-4 py-3 rounded-xl flex items-start gap-3 border ${conectado
        ? 'bg-emerald-50 border-emerald-200 text-emerald-700'
        : 'bg-amber-50 border-amber-200 text-amber-700'}`;
    aviso.innerHTML = `
        <i data-lucide="${conectado ? 'check-circle' : 'alert-circle'}" class="w-5 h-5 shrink-0 mt-0.5"></i>
        <div>
            <p class="text-sm font-medium">${conectado ? 'Conectado a la Base de Datos' : 'No hay conexión a la Base de Datos'}</p>
            <p class="text-xs mt-1">${conectado
                ? 'Los reportes se generan con la información actual de tu negocio. «Excel» descarga un CSV; «PDF» abre la vista de impresión (elige «Guardar como PDF»).'
                : 'Los reportes no se pueden generar hasta que el backend y PostgreSQL estén en ejecución.'}</p>
        </div>`;
    BI.refrescarIconos();
}

comprobarConexion();
