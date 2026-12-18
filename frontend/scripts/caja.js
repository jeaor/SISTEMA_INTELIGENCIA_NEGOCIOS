// scripts/caja.js
// Turno de caja: apertura, ingresos y retiros de efectivo, cierre e historial.

lucide.createIcons();

const panelCaja = document.getElementById('panelCaja');
const tablaMovimientos = document.getElementById('tablaMovimientos');
const tablaCajas = document.getElementById('tablaCajas');

let caja = null;

const campoMonto = (nombre, etiqueta, extra = {}) => ({
    nombre, etiqueta, tipo: 'number', atributos: 'min="0" step="0.01"', requerido: true, ...extra,
});

async function cargarCaja() {
    BI.filaEstado(tablaMovimientos, 3, 'cargando');
    try {
        caja = await BI.api('/caja');
    } catch (error) {
        const { titulo, detalle } = BI.mensajeCarga(error);
        BI.panelEstado(panelCaja, 'error', titulo, detalle);
        BI.filaEstado(tablaMovimientos, 3, 'error', titulo, detalle);
        return;
    }
    pintarCaja();
}

function pintarCaja() {
    document.getElementById('seccionMovimientos').classList.toggle('hidden', !caja);
    panelCaja.className = 'bg-white p-6 rounded-2xl border border-slate-100 shadow-sm mb-6';
    if (!caja) {
        panelCaja.innerHTML = `
            <div class="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
                <div>
                    <h2 class="font-bold text-slate-800 text-lg">Tu caja está cerrada</h2>
                    <p class="text-sm text-slate-500 mt-1">Ábrela al empezar el día con el efectivo que tienes para dar vuelto. Mientras esté cerrada puedes vender, pero el efectivo no se suma a ninguna caja.</p>
                </div>
                <button data-al-pulsar="abrirCaja" class="shrink-0 flex items-center gap-2 px-4 py-2 bg-indigo-600 hover:bg-indigo-700 text-white rounded-lg text-sm font-medium transition">
                    <i data-lucide="lock-open" class="w-4 h-4"></i> Abrir caja
                </button>
            </div>`;
        BI.refrescarIconos();
        return;
    }
    const fila = (texto, monto, signo = '') => `
        <div class="flex justify-between py-1.5 text-sm"><dt class="text-slate-500">${texto}</dt>
        <dd class="font-medium text-slate-800">${signo}${BI.moneda(monto)}</dd></div>`;
    panelCaja.innerHTML = `
        <div class="flex flex-col lg:flex-row gap-6 justify-between">
            <div>
                <p class="text-sm text-slate-500">Abierta por ${BI.escapar(caja.usuario)} el ${BI.fecha(caja.abierta_en)}</p>
                <p class="text-sm text-slate-500 mt-4">Debería haber en efectivo</p>
                <p class="text-3xl font-bold text-slate-800" id="montoEsperado">${BI.moneda(caja.esperado)}</p>
                <div class="flex flex-wrap gap-2 mt-5">
                    <button data-al-pulsar="moverEfectivo" data-argumento="ingreso" class="px-3 py-2 border border-slate-200 rounded-lg text-sm font-medium text-slate-700 hover:bg-slate-50 transition">Ingresar efectivo</button>
                    <button data-al-pulsar="moverEfectivo" data-argumento="retiro" class="px-3 py-2 border border-slate-200 rounded-lg text-sm font-medium text-slate-700 hover:bg-slate-50 transition">Retirar efectivo</button>
                    <button data-al-pulsar="cerrarCaja" class="px-3 py-2 bg-indigo-600 hover:bg-indigo-700 text-white rounded-lg text-sm font-medium transition">Cerrar caja</button>
                </div>
            </div>
            <dl class="w-full lg:w-80 divide-y divide-slate-100">
                ${fila('Efectivo inicial', caja.monto_inicial)}
                ${fila('Ventas y cobros en efectivo', caja.cobros, '+ ')}
                ${fila('Reembolsos en efectivo', caja.reembolsos, '− ')}
                ${fila('Otros ingresos', caja.ingresos, '+ ')}
                ${fila('Retiros y gastos', caja.retiros, '− ')}
            </dl>
        </div>`;
    BI.refrescarIconos();

    if (!caja.movimientos.length) {
        BI.filaEstado(tablaMovimientos, 3, 'vacio', 'Sin ingresos ni retiros', 'Las ventas en efectivo ya están sumadas arriba.');
        return;
    }
    tablaMovimientos.innerHTML = caja.movimientos.map((m) => `
        <tr>
            <td class="px-6 py-3 text-slate-600 whitespace-nowrap">${BI.fecha(m.fecha)}</td>
            <td class="px-6 py-3 text-slate-800">${BI.escapar(m.motivo)}</td>
            <td class="px-6 py-3 text-right font-medium ${m.monto < 0 ? 'text-rose-600' : 'text-emerald-700'}">${BI.moneda(m.monto)}</td>
        </tr>`).join('');
}

const pintarRespuesta = (respuesta) => { caja = respuesta; pintarCaja(); };

function abrirCaja() {
    BI.formulario({
        titulo: 'Abrir caja',
        campos: [campoMonto('monto_inicial', 'Efectivo con el que empiezas (S/)', { ayuda: 'Cuenta los billetes y monedas. Si no hay nada, escribe 0.' })],
        boton: 'Abrir caja',
        enviar: (datos) => BI.api('/caja/abrir', { metodo: 'POST', datos }),
        despues: pintarRespuesta,
    });
}

function moverEfectivo(tipo) {
    const retiro = tipo === 'retiro';
    BI.formulario({
        titulo: retiro ? 'Retirar efectivo' : 'Ingresar efectivo',
        campos: [
            campoMonto('monto', 'Monto (S/)'),
            { nombre: 'motivo', etiqueta: 'Motivo', requerido: true, atributos: `maxlength="200" placeholder="${retiro ? 'Ej. Depósito al banco' : 'Ej. Más sencillo para vuelto'}"` },
        ],
        enviar: (datos) => BI.api('/caja/movimientos', { metodo: 'POST', datos: { tipo, ...datos } }),
        despues: pintarRespuesta,
    });
}

function cerrarCaja() {
    BI.formulario({
        titulo: 'Cerrar caja',
        texto: `Según el sistema debería haber ${BI.moneda(caja.esperado)}. Cuenta el efectivo y escribe lo que hay de verdad.`,
        campos: [
            campoMonto('monto_contado', 'Efectivo contado (S/)'),
            { nombre: 'nota', etiqueta: 'Nota (opcional)', atributos: 'maxlength="200" placeholder="Ej. Faltó sencillo"' },
        ],
        boton: 'Cerrar caja',
        enviar: (datos) => BI.api('/caja/cerrar', { metodo: 'POST', datos }),
        despues: (cerrada) => {
            caja = null;
            pintarCaja();
            cargarHistorial();
            BI.avisar(`Caja cerrada\n\n${textoDiferencia(cerrada.diferencia)}.`, cerrada.diferencia === 0 ? 'exito' : 'atencion');
        },
    });
}

const textoDiferencia = (d) => (d === 0 ? 'Cuadró exacto' : `${d > 0 ? 'Sobraron' : 'Faltaron'} ${BI.moneda(Math.abs(d))}`);

async function cargarHistorial() {
    BI.filaEstado(tablaCajas, 6, 'cargando');
    let cajas;
    try {
        cajas = await BI.api('/caja/historial');
    } catch (error) {
        const { titulo, detalle } = BI.mensajeCarga(error);
        BI.filaEstado(tablaCajas, 6, 'error', titulo, detalle);
        return;
    }
    if (!cajas.length) {
        BI.filaEstado(tablaCajas, 6, 'vacio', 'Aún no hay cajas cerradas');
        return;
    }
    const color = (d) => (d === 0 ? 'text-emerald-700' : d < 0 ? 'text-rose-600' : 'text-amber-700');
    tablaCajas.innerHTML = cajas.map((c) => `
        <tr class="hover:bg-slate-50">
            <td class="px-6 py-4 font-medium text-slate-800">${BI.escapar(c.usuario)}</td>
            <td class="px-6 py-4 text-slate-600">${BI.fecha(c.abierta_en)}</td>
            <td class="px-6 py-4 text-slate-600">${BI.fecha(c.cerrada_en)}</td>
            <td class="px-6 py-4 text-right text-slate-600">${BI.moneda(c.esperado)}</td>
            <td class="px-6 py-4 text-right text-slate-600">${BI.moneda(c.contado)}</td>
            <td class="px-6 py-4 text-right">
                <p class="font-medium ${color(c.diferencia)}">${textoDiferencia(c.diferencia)}</p>
                ${c.nota ? `<p class="text-xs text-slate-500">${BI.escapar(c.nota)}</p>` : ''}
            </td>
        </tr>`).join('');
}

cargarCaja();
cargarHistorial();
