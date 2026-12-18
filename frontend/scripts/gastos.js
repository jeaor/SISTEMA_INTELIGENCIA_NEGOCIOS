// scripts/gastos.js
// Gastos del negocio y ganancia final del mes (solo administrador).

if (!BI.esAdmin()) BI.irA('index.html');
lucide.createIcons();

const tablaGastos = document.getElementById('tablaGastos');
const COLUMNAS = 5;
const LIMITE = 200;
const CATEGORIAS = ['Alquiler', 'Luz, agua e internet', 'Sueldos', 'Transporte', 'Publicidad', 'Mantenimiento', 'Impuestos', 'Otros'];

let gastos = [];

async function cargarGastos() {
    BI.filaEstado(tablaGastos, COLUMNAS, 'cargando');
    try {
        gastos = await BI.api(`/gastos?limite=${LIMITE}`);
    } catch (error) {
        const { titulo, detalle } = BI.mensajeCarga(error);
        BI.filaEstado(tablaGastos, COLUMNAS, 'error', titulo, detalle);
        return;
    }
    if (!gastos.length) {
        BI.filaEstado(tablaGastos, COLUMNAS, 'vacio', 'Aún no hay gastos registrados', 'Anota el alquiler, la luz, los sueldos y otros pagos.');
        return;
    }
    tablaGastos.innerHTML = gastos.map((g) => `
        <tr class="hover:bg-slate-50">
            <td class="px-6 py-4 text-slate-600 whitespace-nowrap">${BI.fechaCorta(g.fecha, { day: '2-digit', month: 'short', year: 'numeric' })}</td>
            <td class="px-6 py-4 font-medium text-slate-800">${BI.escapar(g.categoria)}</td>
            <td class="px-6 py-4 text-slate-600">${BI.escapar(g.descripcion || '—')}
                ${g.movimiento_caja_id ? '<span class="block text-xs text-slate-500">Pagado con efectivo de la caja</span>' : ''}</td>
            <td class="px-6 py-4 text-right font-medium text-slate-800">${BI.moneda(g.monto)}</td>
            <td class="px-6 py-4 text-right">${BI.botonSoloAdmin({ icono: 'trash-2', titulo: 'Eliminar gasto', accion: 'eliminarGasto', argumento: g.id })}</td>
        </tr>`).join('') + BI.filaLimite(COLUMNAS, gastos.length, LIMITE);
    BI.refrescarIconos();
}

function nuevoGasto() {
    BI.formulario({
        titulo: 'Registrar gasto',
        campos: [
            { nombre: 'fecha', etiqueta: 'Fecha', tipo: 'date', valor: BI.hoy(), requerido: true, atributos: `max="${BI.hoy()}"` },
            { nombre: 'categoria', etiqueta: 'Categoría', opciones: CATEGORIAS.map((c) => [c, c]) },
            { nombre: 'descripcion', etiqueta: 'Descripción (opcional)', atributos: 'maxlength="200"' },
            { nombre: 'monto', etiqueta: 'Monto (S/)', tipo: 'number', requerido: true, atributos: 'min="0.01" step="0.01"' },
            { nombre: 'desde_caja', etiqueta: 'Lo pagué con efectivo de mi caja abierta', tipo: 'checkbox' },
        ],
        enviar: (datos) => BI.api('/gastos', { metodo: 'POST', datos }),
        despues: cargarGastos,
    });
}

async function eliminarGasto(id) {
    const gasto = gastos.find((g) => g.id === id);
    if (!await BI.confirmar(`¿Eliminar el gasto de ${BI.moneda(gasto.monto)} (${gasto.categoria})?`)) return;
    try {
        await BI.api(`/gastos/${id}`, { metodo: 'DELETE' });
        await cargarGastos();
    } catch (error) {
        BI.avisar(error.message);
    }
}

async function exportarGastos() {
    let filas;
    try {
        filas = await BI.apiTodo('/gastos');
    } catch (error) {
        BI.avisar(`No se pudo exportar.\n\n${error.message}`);
        return;
    }
    if (!filas.length) {
        BI.avisar('No hay gastos para exportar.');
        return;
    }
    BI.descargarCsv(`gastos_${BI.hoy()}.csv`, [
        { titulo: 'Fecha', valor: (g) => g.fecha },
        { titulo: 'Categoría', valor: (g) => g.categoria },
        { titulo: 'Descripción', valor: (g) => g.descripcion || '' },
        { titulo: 'Monto (S/)', valor: (g) => g.monto.toFixed(2) },
    ], filas);
}

if (BI.esAdmin()) cargarGastos();
