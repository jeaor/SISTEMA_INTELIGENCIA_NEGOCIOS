// scripts/dashboard.js
// Resumen del negocio: KPIs del año, tendencia mensual, métodos de pago,
// pedidos recientes y meta mensual.

lucide.createIcons();

const MESES = ['Ene', 'Feb', 'Mar', 'Abr', 'May', 'Jun', 'Jul', 'Ago', 'Sep', 'Oct', 'Nov', 'Dic'];
const COLORES_METODO = {
    efectivo: '#10B981',
    tarjeta: '#6366F1',
    transferencia: '#F59E0B',
    yape_plin: '#8B5CF6',
    credito: '#E11D48',
};

const graficoTendencia = document.getElementById('graficoTendencia');
const graficoMetodos = document.getElementById('graficoMetodos');
const leyendaMetodos = document.getElementById('leyendaMetodos');
const tablaPedidos = document.getElementById('tablaPedidos');

let ventasDelMes = null;
let metaMensual = null;

async function cargarTablero() {
    BI.panelEstado(graficoTendencia, 'cargando');
    BI.panelEstado(graficoMetodos, 'cargando');
    BI.filaEstado(tablaPedidos, 4, 'cargando');

    let datos;
    try {
        [datos, { meta_mensual: metaMensual }] = await Promise.all([BI.api('/tablero'), BI.api('/negocio')]);
    } catch (error) {
        const { titulo, detalle } = BI.mensajeCarga(error);
        BI.panelEstado(graficoTendencia, 'error', titulo, detalle);
        BI.panelEstado(graficoMetodos, 'error', 'Sin datos', titulo);
        BI.filaEstado(tablaPedidos, 4, 'error', titulo, detalle);
        document.getElementById('metaMensaje').textContent = titulo;
        return;
    }

    document.getElementById('etiquetaPeriodo').textContent = `Año ${datos.anio}`;
    document.getElementById('leyendaActual').textContent = datos.anio;
    document.getElementById('leyendaAnterior').textContent = datos.anio - 1;

    BI.ponerKpi('kpiIngresos', BI.moneda(datos.ingresos_anio));
    BI.ponerKpi('kpiPedidos', BI.numero(datos.pedidos_anio));
    BI.ponerKpi('kpiClientesNuevos', BI.numero(datos.clientes_nuevos_mes));
    BI.ponerKpi('kpiTicket', BI.moneda(datos.ticket_promedio));

    dibujarTendencia(datos);
    dibujarMetodos(datos.metodos_pago);
    pintarPedidos(datos.pedidos_recientes);

    ventasDelMes = datos.ventas_mes;
    await traerMetaAnterior();
    pintarMeta();
}

function dibujarTendencia(datos) {
    const mesActual = new Date().getMonth(); // 0-11
    // Los meses futuros del año actual se dejan vacíos en lugar de en cero.
    const actual = datos.tendencia.map((p, i) => (i <= mesActual ? p.actual : null));
    const anterior = datos.tendencia.map((p) => p.anterior);

    new Chart(BI.prepararLienzo(graficoTendencia), {
        type: 'line',
        data: {
            labels: MESES,
            datasets: [
                {
                    label: String(datos.anio), data: actual, borderColor: '#4F46E5',
                    backgroundColor: 'rgba(79, 70, 229, 0.08)', fill: true, tension: 0.35,
                    pointRadius: 3, borderWidth: 2,
                },
                {
                    label: String(datos.anio - 1), data: anterior, borderColor: '#94A3B8',
                    borderDash: [5, 5], tension: 0.35, pointRadius: 0, borderWidth: 2,
                },
            ],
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
                x: { grid: { display: false } },
            },
        },
    });
}

function dibujarMetodos(metodos) {
    if (!metodos.length) {
        BI.panelEstado(graficoMetodos, 'vacio', 'Sin ventas este año', 'Registra una venta para ver la distribución.');
        leyendaMetodos.innerHTML = '';
        return;
    }
    const total = metodos.reduce((suma, m) => suma + m.total, 0);
    const colores = metodos.map((m) => COLORES_METODO[m.metodo_pago] || '#64748B');

    new Chart(BI.prepararLienzo(graficoMetodos), {
        type: 'doughnut',
        data: {
            labels: metodos.map((m) => BI.metodoPago(m.metodo_pago)),
            datasets: [{ data: metodos.map((m) => m.total), backgroundColor: colores, borderWidth: 0 }],
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            cutout: '72%',
            plugins: {
                legend: { display: false },
                tooltip: { callbacks: { label: (c) => `${c.label}: ${BI.moneda(c.parsed)}` } },
            },
        },
    });

    leyendaMetodos.innerHTML = metodos.map((m, i) => `
        <li class="flex items-center justify-between">
            <span class="flex items-center gap-2 text-slate-600">
                <span class="w-2.5 h-2.5 rounded-full" style="background:${colores[i]}"></span>
                ${BI.escapar(BI.metodoPago(m.metodo_pago))}
            </span>
            <span class="font-medium text-slate-800">${Math.round((m.total / total) * 100)}%</span>
        </li>`).join('');
}

function pintarPedidos(pedidos) {
    if (!pedidos.length) {
        BI.filaEstado(tablaPedidos, 4, 'vacio', 'Aún no hay ventas registradas', 'Los pedidos aparecerán aquí cuando registres tu primera venta.');
        return;
    }
    tablaPedidos.innerHTML = pedidos.map((p) => {
        const productos = p.lineas.map((l) => l.producto);
        const resumen = productos.length > 1 ? `${productos[0]} y ${productos.length - 1} más` : (productos[0] || '—');
        return `
        <tr class="hover:bg-slate-50">
            <td class="px-6 py-4">
                <p class="font-medium text-slate-800">${BI.escapar(p.cliente || 'Público general')}</p>
                <p class="text-xs text-slate-400">${p.codigo} · ${BI.fecha(p.fecha)}</p>
            </td>
            <td class="px-6 py-4 text-slate-600">${BI.escapar(resumen)}</td>
            <td class="px-6 py-4">${BI.insigniaEstado(p.estado)}</td>
            <td class="px-6 py-4 text-right font-medium text-slate-800">${BI.moneda(p.total)}</td>
        </tr>`;
    }).join('');
}

// ---------------------------------------------------------------- Meta mensual
// Se guarda en la base de datos: todos ven la misma y la define el administrador.

const botonMeta = document.getElementById('btnMeta');
botonMeta.hidden = !BI.esAdmin();

async function guardarMeta(valor) {
    ({ meta_mensual: metaMensual } = await BI.api('/negocio', { metodo: 'PATCH', datos: { meta_mensual: valor } }));
}

// Antes la meta se guardaba en el navegador: se pasa una sola vez a la base.
async function traerMetaAnterior() {
    const anterior = Number(localStorage.getItem('metaMensual'));
    if (!BI.esAdmin() || !anterior) return;
    try {
        if (metaMensual === null) await guardarMeta(anterior.toFixed(2));
        localStorage.removeItem('metaMensual');
    } catch {
        // Se volverá a intentar la próxima vez.
    }
}

function pintarMeta() {
    if (ventasDelMes === null) return;
    const meta = metaMensual || 0;
    const actual = document.getElementById('metaActual');
    const objetivo = document.getElementById('metaObjetivo');
    const barra = document.getElementById('metaBarra');
    const porcentaje = document.getElementById('metaPorcentaje');
    const mensaje = document.getElementById('metaMensaje');

    actual.textContent = BI.moneda(ventasDelMes);
    if (!meta) {
        objetivo.textContent = 'vendido este mes';
        barra.style.width = '0%';
        porcentaje.textContent = 'Sin meta definida';
        mensaje.textContent = BI.esAdmin() ? 'Pulsa el lápiz para definir la meta de ventas del mes.' : 'El administrador puede definir la meta del mes.';
        return;
    }
    const avance = Math.round((ventasDelMes / meta) * 100);
    objetivo.textContent = `de ${BI.moneda(meta)}`;
    barra.style.width = `${Math.min(avance, 100)}%`;
    porcentaje.textContent = `${avance}% completado`;
    mensaje.textContent = avance >= 100
        ? '¡Meta alcanzada! Excelente trabajo.'
        : `Faltan ${BI.moneda(meta - ventasDelMes)} para alcanzar la meta.`;
}

function definirMeta() {
    BI.formulario({
        titulo: 'Meta mensual',
        campos: [{
            nombre: 'meta', etiqueta: 'Meta de ventas del mes (S/)', tipo: 'number', valor: metaMensual ?? '',
            atributos: 'min="1" step="0.01"', ayuda: 'Déjalo vacío para quitar la meta.',
        }],
        enviar: ({ meta }) => guardarMeta(meta || null),
        despues: pintarMeta,
    });
}

cargarTablero();
