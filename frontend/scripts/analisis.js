// scripts/analisis.js
// Análisis de ventas por periodo: diario (30 días), semanal (12 semanas) y
// mensual (12 meses).

lucide.createIcons();

const graficoIngresos = document.getElementById('graficoIngresos');
const tablaTop = document.getElementById('tablaTop');
const subtituloSerie = document.getElementById('subtituloSerie');

// Solo el administrador recibe del servidor los datos de ganancia.
const VER_GANANCIA = BI.esAdmin();
const COLUMNAS = VER_GANANCIA ? 5 : 4;
if (VER_GANANCIA) {
    document.getElementById('bloqueGanancia').classList.remove('hidden');
    document.getElementById('columnaGanancia').classList.remove('hidden');
    document.getElementById('leyendaGanancia').classList.replace('hidden', 'flex');
}

const PERIODOS = {
    diario: { subtitulo: 'Ingresos por día, últimos 30 días.', etiqueta: (f) => BI.fechaCorta(f) },
    semanal: { subtitulo: 'Ingresos por semana, últimas 12 semanas.', etiqueta: (f) => `Sem. ${BI.fechaCorta(f)}` },
    mensual: { subtitulo: 'Ingresos por mes, últimos 12 meses.', etiqueta: (f) => BI.fechaCorta(f, { month: 'short', year: '2-digit' }) },
};

let periodoActual = 'diario';
let datosActuales = null;
let grafico = null;

// Animación del selector de periodo (fondo deslizante).
function cambiarFiltro(periodo) {
    const posiciones = { diario: '0%', semanal: '100%', mensual: '200%' };
    document.getElementById('slider-indicator').style.transform = `translateX(${posiciones[periodo]})`;
    for (const nombre of Object.keys(posiciones)) {
        const boton = document.getElementById(`btn-${nombre}`);
        const activo = nombre === periodo;
        boton.classList.toggle('text-indigo-600', activo);
        boton.classList.toggle('text-slate-500', !activo);
    }
    periodoActual = periodo;
    cargarAnalisis();
}

async function cargarAnalisis() {
    const periodo = periodoActual;
    subtituloSerie.textContent = PERIODOS[periodo].subtitulo;
    BI.filaEstado(tablaTop, COLUMNAS, 'cargando');

    let datos;
    try {
        datos = await BI.api(`/analisis?periodo=${periodo}`);
    } catch (error) {
        const { titulo, detalle } = BI.mensajeCarga(error);
        if (grafico) { grafico.destroy(); grafico = null; }
        BI.panelEstado(graficoIngresos, 'error', titulo, detalle);
        BI.filaEstado(tablaTop, COLUMNAS, 'error', titulo, detalle);
        return;
    }
    if (periodo !== periodoActual) return; // El usuario cambió de pestaña mientras cargaba.
    datosActuales = datos;

    BI.ponerKpi('kpiVentas', BI.moneda(datos.ventas_periodo));
    BI.ponerKpi('kpiTop', datos.producto_top || 'Sin ventas');
    document.getElementById('kpiTop').title = datos.producto_top || '';
    BI.ponerKpi('kpiUnidades', BI.numero(datos.unidades_vendidas));
    BI.ponerKpi('kpiTicket', BI.moneda(datos.ticket_promedio));

    if (VER_GANANCIA) pintarGanancia(datos);

    dibujarSerie(datos.serie, PERIODOS[periodo].etiqueta);
    pintarRanking(datos.top_productos);
}

function pintarGanancia(datos) {
    BI.ponerKpi('kpiGanancia', datos.ganancia === null ? 'Sin costos' : BI.moneda(datos.ganancia));
    BI.ponerKpi('kpiMargen', datos.margen === null ? '—' : `${datos.margen.toLocaleString('es-PE')}%`);
    BI.ponerKpi('kpiGastos', BI.moneda(datos.gastos));
    BI.ponerKpi('kpiNeta', datos.ganancia_neta === null ? 'Sin costos' : BI.moneda(datos.ganancia_neta));
    const aviso = document.getElementById('avisoCosto');
    aviso.classList.toggle('hidden', !datos.ingresos_sin_costo);
    aviso.textContent = `La ganancia no incluye ${BI.moneda(datos.ingresos_sin_costo)} en ventas de productos que no tenían costo registrado. Regístralo en Inventario para las próximas ventas.`;
}

function dibujarSerie(serie, formatoEtiqueta) {
    const etiquetas = serie.map((p) => formatoEtiqueta(p.etiqueta));
    const valores = serie.map((p) => p.total);
    const ganancias = serie.map((p) => p.ganancia);
    if (grafico) {
        grafico.data.labels = etiquetas;
        grafico.data.datasets[0].data = valores;
        if (VER_GANANCIA) grafico.data.datasets[1].data = ganancias;
        grafico.update();
        return;
    }
    grafico = new Chart(BI.prepararLienzo(graficoIngresos), {
        type: 'line',
        data: {
            labels: etiquetas,
            datasets: [{
                label: 'Ingresos', data: valores, borderColor: '#10B981',
                backgroundColor: 'rgba(16, 185, 129, 0.1)', fill: true, tension: 0.3,
                pointRadius: 3, borderWidth: 2,
            }, ...(VER_GANANCIA ? [{
                label: 'Ganancia', data: ganancias, borderColor: '#6366F1', backgroundColor: '#6366F1',
                tension: 0.3, pointRadius: 3, borderWidth: 2,
            }] : [])],
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            interaction: { mode: 'index', intersect: false },
            plugins: {
                legend: { display: false },
                tooltip: { callbacks: { label: (c) => `${c.dataset.label}: ${BI.moneda(c.parsed.y)}` } },
            },
            scales: {
                y: { beginAtZero: true, ticks: { callback: (v) => BI.moneda(v) }, grid: { color: '#F1F5F9' } },
                x: { grid: { display: false }, ticks: { maxRotation: 0, autoSkipPadding: 12 } },
            },
        },
    });
}

function pintarRanking(productos) {
    if (!productos.length) {
        BI.filaEstado(tablaTop, COLUMNAS, 'vacio', 'Sin ventas en este periodo', 'El ranking aparecerá cuando registres ventas.');
        return;
    }
    tablaTop.innerHTML = productos.map((p, i) => `
        <tr class="hover:bg-slate-50">
            <td class="px-6 py-4">
                <span class="inline-flex w-6 h-6 mr-2 rounded-full bg-indigo-50 text-indigo-600 text-xs font-bold items-center justify-center">${i + 1}</span>
                <span class="font-medium text-slate-800">${BI.escapar(p.producto)}</span>
            </td>
            <td class="px-6 py-4 text-slate-600">${BI.escapar(p.categoria || '—')}</td>
            <td class="px-6 py-4 text-slate-800">${BI.numero(p.unidades)}</td>
            <td class="px-6 py-4 text-right font-medium text-slate-800">${BI.moneda(p.ingresos)}</td>
            ${VER_GANANCIA ? `<td class="px-6 py-4 text-right font-medium text-slate-800">${p.ganancia === null ? 'Sin costo' : BI.moneda(p.ganancia)}</td>` : ''}
        </tr>`).join('');
}

function exportarRanking() {
    if (!datosActuales || !datosActuales.top_productos.length) {
        BI.avisar('No hay datos para exportar en este periodo.');
        return;
    }
    BI.descargarCsv(`top_productos_${periodoActual}_${BI.hoy()}.csv`, [
        { titulo: 'Producto', valor: (p) => p.producto },
        { titulo: 'Categoría', valor: (p) => p.categoria || '' },
        { titulo: 'Unidades vendidas', valor: (p) => p.unidades },
        { titulo: 'Ingresos (S/)', valor: (p) => p.ingresos.toFixed(2) },
        ...(VER_GANANCIA ? [{ titulo: 'Ganancia (S/)', valor: (p) => p.ganancia?.toFixed(2) ?? '' }] : []),
    ], datosActuales.top_productos);
}

document.getElementById('btnExportar').addEventListener('click', exportarRanking);

cargarAnalisis();
