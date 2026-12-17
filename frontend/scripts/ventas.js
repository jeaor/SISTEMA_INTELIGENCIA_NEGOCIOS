// scripts/ventas.js
// Registro de ventas: KPIs, flujo diario, historial con búsqueda y filtros,
// y registro de nuevas ventas. El detalle de cada venta está en ticket.js.

lucide.createIcons();

const tablaVentas = document.getElementById('tablaVentas');
const graficoFlujo = document.getElementById('graficoFlujo');
const buscarVenta = document.getElementById('buscarVenta');
const filtroEstado = document.getElementById('filtroEstado');
const avisoPorCobrar = document.getElementById('avisoPorCobrar');
const COLUMNAS = 7;
const LIMITE = 200;

let ventasMostradas = [];
let productosDisponibles = [];
let grafico = null;

// ---------------------------------------------------------------- Resumen

async function cargarResumen() {
    if (!grafico) BI.panelEstado(graficoFlujo, 'cargando');
    try {
        const datos = await BI.api('/ventas/resumen');
        BI.ponerKpi('kpiHoy', BI.moneda(datos.ventas_hoy));
        BI.ponerKpi('kpiMes', BI.moneda(datos.ventas_mes));
        BI.ponerKpi('kpiTransacciones', BI.numero(datos.transacciones_mes));
        BI.ponerKpi('kpiMetodo', datos.metodo_mas_usado ? BI.metodoPago(datos.metodo_mas_usado) : 'Sin ventas');
        avisoPorCobrar.classList.toggle('hidden', !datos.por_cobrar);
        avisoPorCobrar.textContent = `Tus clientes te deben ${BI.moneda(datos.por_cobrar)}. Pulsa aquí para ver las ventas pendientes.`;
        dibujarFlujo(datos.flujo_diario);
    } catch (error) {
        const { titulo, detalle } = BI.mensajeCarga(error);
        grafico = null;
        BI.panelEstado(graficoFlujo, 'error', titulo, detalle);
    }
}

function dibujarFlujo(serie) {
    const etiquetas = serie.map((p) => BI.fechaCorta(p.etiqueta));
    const valores = serie.map((p) => p.total);
    if (grafico) {
        grafico.data.labels = etiquetas;
        grafico.data.datasets[0].data = valores;
        grafico.update();
        return;
    }
    grafico = new Chart(BI.prepararLienzo(graficoFlujo), {
        type: 'bar',
        data: {
            labels: etiquetas,
            datasets: [{ label: 'Ingresos', data: valores, backgroundColor: '#6366F1', borderRadius: 4, maxBarThickness: 18 }],
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: { display: false },
                tooltip: { callbacks: { label: (c) => BI.moneda(c.parsed.y) } },
            },
            scales: {
                y: { beginAtZero: true, ticks: { callback: (v) => BI.moneda(v) }, grid: { color: '#F1F5F9' } },
                x: { grid: { display: false }, ticks: { maxRotation: 0, autoSkipPadding: 12 } },
            },
        },
    });
}

// ---------------------------------------------------------------- Historial

function filtrosActuales() {
    const filtros = {};
    if (buscarVenta.value.trim()) filtros.buscar = buscarVenta.value.trim();
    if (filtroEstado.value) filtros.estado = filtroEstado.value;
    return filtros;
}

async function cargarVentas() {
    const filtros = filtrosActuales();

    BI.filaEstado(tablaVentas, COLUMNAS, 'cargando');
    try {
        ventasMostradas = await BI.api(`/ventas?${new URLSearchParams({ ...filtros, limite: LIMITE })}`);
    } catch (error) {
        const { titulo, detalle } = BI.mensajeCarga(error);
        BI.filaEstado(tablaVentas, COLUMNAS, 'error', titulo, detalle);
        return;
    }

    if (!ventasMostradas.length) {
        const filtrando = Object.keys(filtros).length > 0;
        BI.filaEstado(tablaVentas, COLUMNAS, 'vacio',
            filtrando ? 'Ninguna venta coincide con la búsqueda' : 'Aún no hay ventas registradas',
            filtrando ? 'Prueba con otro término o estado.' : 'Pulsa «Nueva Venta» para registrar la primera.');
        return;
    }

    tablaVentas.innerHTML = ventasMostradas.map((v) => `
        <tr class="hover:bg-slate-50 ${v.estado === 'anulado' ? 'opacity-60' : ''}">
            <td class="px-6 py-4 font-mono text-xs text-slate-600 whitespace-nowrap" title="${v.id}">${v.codigo}</td>
            <td class="px-6 py-4">
                <p class="font-medium text-slate-800">${BI.escapar(v.cliente || 'Público general')}</p>
                <p class="text-xs text-slate-400">${BI.escapar(v.lineas.map((l) => `${l.cantidad} × ${l.producto}`).join(', '))}</p>
            </td>
            <td class="px-6 py-4 text-slate-600">${BI.fecha(v.fecha)}</td>
            <td class="px-6 py-4 text-slate-600">${BI.metodoPago(v.metodo_pago)}</td>
            <td class="px-6 py-4">${BI.insigniaEstado(v.estado)}</td>
            <td class="px-6 py-4 text-right font-medium text-slate-800">${BI.moneda(v.total)}
                ${v.saldo ? `<p class="text-xs font-normal text-amber-700">Debe ${BI.moneda(v.saldo)}</p>` : ''}</td>
            <td class="px-6 py-4 text-right">
                <button onclick="verVenta(ventasMostradas.find((v) => v.id === '${v.id}'))" title="Ver ticket y opciones" aria-label="Ver ticket y opciones de ${v.codigo}"
                    class="p-1.5 text-slate-400 hover:text-indigo-600 hover:bg-indigo-50 rounded-lg transition">
                    <i data-lucide="receipt-text" class="w-4 h-4"></i></button>
            </td>
        </tr>`).join('') + BI.filaLimite(COLUMNAS, ventasMostradas.length, LIMITE);
    BI.refrescarIconos();
}

async function exportarVentas() {
    let filas;
    try {
        filas = await BI.apiTodo('/ventas', filtrosActuales());
    } catch (error) {
        alert(`No se pudo exportar.\n\n${error.message}`);
        return;
    }
    if (!filas.length) {
        alert('No hay ventas para exportar.');
        return;
    }
    BI.descargarCsv(`ventas_${BI.hoy()}.csv`, [
        { titulo: 'Código', valor: (v) => v.codigo },
        { titulo: 'Fecha', valor: (v) => BI.fecha(v.fecha) },
        { titulo: 'Cliente', valor: (v) => v.cliente || 'Público general' },
        { titulo: 'Productos', valor: (v) => v.lineas.map((l) => `${l.cantidad} x ${l.producto}`).join(', ') },
        { titulo: 'Método de pago', valor: (v) => BI.metodoPago(v.metodo_pago) },
        { titulo: 'Estado', valor: (v) => v.estado },
        { titulo: 'Descuento (S/)', valor: (v) => v.descuento.toFixed(2) },
        { titulo: 'Total (S/)', valor: (v) => v.total.toFixed(2) },
        { titulo: 'Por cobrar (S/)', valor: (v) => v.saldo.toFixed(2) },
    ], filas);
}

// ------------------------------------------------------------ Nueva venta

const modal = BI.crearModal('modalVenta', 'formVenta');
const selectCliente = document.getElementById('ventaCliente');
const inputProducto = document.getElementById('ventaProducto');
const listaResultados = document.getElementById('ventaResultados');
const listaLineas = document.getElementById('ventaLineas');
const textoTotal = document.getElementById('ventaTotal');
const inputDescuento = document.getElementById('ventaDescuento');
const textoStock = document.getElementById('ventaStock');
const MAXIMO_RESULTADOS = 100;

let carrito = []; // [{ producto, cantidad }]
let productosCargados = false;

// La venta se registra en dos pasos: 1. productos, 2. pago.
function mostrarPaso(paso) {
    document.querySelectorAll('#modalVenta [data-paso]').forEach((el) => {
        el.hidden = el.dataset.paso !== String(paso);
    });
    document.getElementById('tituloVenta').textContent = paso === 1 ? 'Elige los productos' : 'Cliente y pago';
    document.getElementById('pasoVenta').textContent = `Paso ${paso} de 2`;
}

function continuarAlPago() {
    if (!carritoValido()) return;
    document.getElementById('ventaResumen').innerHTML = carrito.map((l) => `
        <li class="py-2.5 flex justify-between gap-3">
            <span class="text-slate-700">${l.cantidad} × ${BI.escapar(l.producto.nombre)}</span>
            <span class="font-medium text-slate-800 whitespace-nowrap">${BI.moneda(centimos(l) / 100)}</span>
        </li>`).join('');
    mostrarPaso(2);
    selectCliente.focus();
}

// En el celular no se enfoca el buscador: abriría el teclado y taparía la lista.
function enfocarBuscador() {
    if (matchMedia('(pointer: fine)').matches) inputProducto.focus();
}

async function abrirModalVenta() {
    mostrarPaso(1);
    modal.abrir();
    qrYapePlin = null;
    carrito = [];
    productosDisponibles = [];
    productosCargados = false;
    inputProducto.value = '';
    inputDescuento.value = '';
    buscarProductos();
    pintarCarrito();
    mostrarAvisoPago();
    textoStock.textContent = 'Cargando clientes y productos…';
    try {
        const [clientes, productos] = await Promise.all([BI.apiTodo('/clientes'), BI.apiTodo('/productos')]);
        selectCliente.innerHTML = '<option value="">Público general (sin cliente)</option>' +
            clientes.map((c) => `<option value="${c.id}">${BI.escapar(c.nombre)}</option>`).join('');

        // Primero los que se pueden vender; los agotados quedan al final.
        productosDisponibles = productos.sort((a, b) => (a.stock === 0) - (b.stock === 0) || a.nombre.localeCompare(b.nombre, 'es'));
        productosCargados = true;
        textoStock.textContent = '';
        buscarProductos();
        enfocarBuscador();
    } catch (error) {
        textoStock.textContent = BI.mensajeCarga(error).titulo;
    }
}

function cerrarModalVenta() {
    modal.cerrar();
    textoStock.textContent = '';
    setTimeout(mostrarAvisoPago, 250); // tras el reset del formulario vuelve a "Efectivo"
}

// ---------------------------------------------- Indicaciones por método de pago

const selectMetodo = document.getElementById('ventaMetodo');
const avisoPago = document.getElementById('avisoPago');
let qrYapePlin = null; // Se pide al abrir el modal, por si el admin lo cambió.

const AVISOS_POS = {
    tarjeta: {
        titulo: 'Cobro con tarjeta en el POS',
        pasos: [
            'Ingresa el monto en el POS y pide al cliente que acerque, inserte o deslice su tarjeta.',
            'Espera a que el POS muestre «Aprobado» y entrega el voucher al cliente.',
            'Registra la venta solo cuando el pago esté aprobado.',
        ],
    },
    transferencia: {
        titulo: 'Cobro por transferencia en el POS',
        pasos: [
            'Genera el cobro por transferencia desde el POS e indica al cliente el monto exacto.',
            'Confirma en el POS o en la cuenta del negocio que el abono fue recibido.',
            'Registra la venta solo cuando la transferencia esté confirmada.',
        ],
    },
};

function cajaAviso(color, icono, titulo, cuerpo) {
    return `<div class="rounded-xl border p-4 bg-${color}-50 border-${color}-200 text-${color}-800">
        <div class="flex items-start gap-3">
            <i data-lucide="${icono}" class="w-5 h-5 shrink-0 mt-0.5"></i>
            <div class="text-sm w-full">
                <p class="font-semibold">${titulo}</p>
                ${cuerpo}
            </div>
        </div>
    </div>`;
}

async function mostrarAvisoPago() {
    const metodo = selectMetodo.value;

    if (AVISOS_POS[metodo]) {
        const { titulo, pasos } = AVISOS_POS[metodo];
        avisoPago.innerHTML = cajaAviso('indigo', metodo === 'tarjeta' ? 'credit-card' : 'landmark', titulo,
            `<ol class="mt-1 space-y-0.5 list-decimal list-inside text-indigo-700">
                ${pasos.map((p) => `<li>${p}</li>`).join('')}
            </ol>`);
    } else if (metodo === 'credito') {
        avisoPago.innerHTML = cajaAviso('amber', 'hand-coins', 'Venta al crédito', `
            <p class="mt-1">Elige el cliente que queda debiendo. Cuando pague todo o una parte, regístralo desde el ticket de la venta con «Cobrar».</p>`);
    } else if (metodo === 'yape_plin') {
        avisoPago.innerHTML = cajaAviso('violet', 'qr-code', 'Cobro con Yape / Plin', '<p class="mt-1 text-violet-700">Cargando código QR…</p>');
        avisoPago.classList.remove('hidden');
        BI.refrescarIconos();
        try {
            qrYapePlin ??= await BI.api('/pagos/qr-yape-plin');
        } catch (error) {
            if (selectMetodo.value !== 'yape_plin') return;
            avisoPago.innerHTML = cajaAviso('amber', 'alert-triangle', 'No se pudo cargar el código QR', `<p class="mt-1">${BI.escapar(BI.mensajeCarga(error).titulo)}</p>`);
            BI.refrescarIconos();
            return;
        }
        if (selectMetodo.value !== 'yape_plin') return; // El usuario cambió de método mientras cargaba.
        avisoPago.innerHTML = qrYapePlin.configurado && qrYapePlin.imagen.startsWith('data:image/')
            ? cajaAviso('violet', 'qr-code', 'Cobro con Yape / Plin', `
                <p class="mt-1 text-violet-700">Muestra este código al cliente para que lo escanee.</p>
                <img src="${qrYapePlin.imagen}" alt="Código QR de Yape / Plin del negocio"
                    class="mt-3 mx-auto w-52 h-52 object-contain bg-white rounded-lg border border-violet-100 p-2">
                ${qrYapePlin.titular ? `<p class="mt-2 text-center text-violet-900">Titular: <span class="font-semibold">${BI.escapar(qrYapePlin.titular)}</span></p>` : ''}
                <p class="mt-2 text-xs text-violet-700">Antes de registrar, verifica en la app que el pago llegó${qrYapePlin.titular ? ' a ese nombre' : ''} y por el monto correcto.</p>`)
            : cajaAviso('amber', 'alert-triangle', 'Código QR no configurado', `
                <p class="mt-1">El administrador aún no ha subido el QR de Yape / Plin. Se configura en <span class="font-medium">Configuración → Código QR de Yape / Plin</span>.</p>`);
    } else {
        avisoPago.innerHTML = '';
        avisoPago.classList.add('hidden');
        return;
    }
    avisoPago.classList.remove('hidden');
    BI.refrescarIconos();
}

// Lo escrito puede ser parte del nombre o del SKU, sin importar tildes.
const normalizar = (texto) => texto.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase().trim();

// Sin texto devuelve todos, para elegir de la lista sin recordar el nombre.
function productosEncontrados() {
    const texto = normalizar(inputProducto.value);
    return productosDisponibles
        .filter((p) => normalizar(p.nombre).includes(texto) || normalizar(p.sku).includes(texto));
}

function buscarProductos() {
    const encontrados = productosEncontrados();
    let aviso = '';
    if (!productosCargados) aviso = 'Cargando productos…';
    else if (!productosDisponibles.length) aviso = 'Aún no hay productos. Regístralos en Inventario.';
    else if (!encontrados.length) aviso = 'Ningún producto coincide.';
    else if (encontrados.length > MAXIMO_RESULTADOS) {
        aviso = `Se muestran ${MAXIMO_RESULTADOS} de ${BI.numero(encontrados.length)}. Escribe parte del nombre para encontrar los demás.`;
    }
    listaResultados.innerHTML = encontrados.slice(0, MAXIMO_RESULTADOS).map((p) => `
        <button type="button" data-agregar="${p.id}" ${p.stock === 0 ? 'disabled' : ''}
            class="p-4 flex flex-col text-left bg-white border border-slate-200 rounded-xl hover:border-indigo-400 hover:bg-indigo-50 transition disabled:opacity-50 disabled:cursor-not-allowed">
            <span class="font-medium text-slate-800">${BI.escapar(p.nombre)}</span>
            <span class="text-xs text-slate-500 mt-0.5">${BI.escapar(p.sku)} · ${p.stock === 0 ? 'Agotado' : `Quedan ${BI.numero(p.stock)}`}</span>
            <span class="w-full mt-auto pt-3 flex items-center justify-between gap-2">
                <span class="text-lg font-bold text-slate-800">${BI.moneda(p.precio)}</span>
                <span data-elegidos class="hidden px-2 py-0.5 rounded-full text-xs font-medium bg-indigo-600 text-white"></span>
            </span>
        </button>`).join('') + (aviso ? `<p class="col-span-full px-1 py-2 text-sm text-slate-500">${aviso}</p>` : '');
    marcarElegidos();
}

// Muestra en cada tarjeta cuántas unidades ya están en la venta.
function marcarElegidos() {
    listaResultados.querySelectorAll('[data-agregar]').forEach((tarjeta) => {
        const cantidad = carrito.find((l) => l.producto.id === tarjeta.dataset.agregar)?.cantidad;
        const marca = tarjeta.querySelector('[data-elegidos]');
        marca.classList.toggle('hidden', !cantidad);
        marca.textContent = `${cantidad} en la venta`;
    });
}

function agregarProducto(producto) {
    const linea = carrito.find((l) => l.producto.id === producto.id);
    const cantidad = (linea?.cantidad || 0) + 1;
    if (cantidad > producto.stock) {
        textoStock.textContent = producto.stock === 0
            ? `«${producto.nombre}» está agotado.`
            : `Solo hay ${producto.stock} unidades de «${producto.nombre}».`;
    } else {
        if (linea) linea.cantidad = cantidad;
        else carrito.push({ producto, cantidad });
        textoStock.textContent = `Agregado: ${producto.nombre}`;
        pintarCarrito();
    }
    // Sin búsqueda no se redibuja la lista, para no perder el lugar.
    if (inputProducto.value) {
        inputProducto.value = '';
        buscarProductos();
    }
    enfocarBuscador();
}

// Se calcula en céntimos para no arrastrar errores de decimales.
const centimos = ({ producto, cantidad }) => Math.round(producto.precio * 100) * (cantidad || 0);
const cantidadValida = ({ producto, cantidad }) => Number.isInteger(cantidad) && cantidad >= 1 && cantidad <= producto.stock;

const subtotalCarrito = () => carrito.reduce((suma, l) => suma + centimos(l), 0);
const centimosDescuento = () => Math.round(Number(inputDescuento.value) * 100);

function pintarCarrito() {
    listaLineas.innerHTML = carrito.map((l) => `
        <div data-linea="${l.producto.id}" class="p-4 bg-white border border-slate-200 rounded-xl text-sm">
            <div class="flex items-start justify-between gap-3">
                <div>
                    <p class="font-medium text-slate-800">${BI.escapar(l.producto.nombre)}</p>
                    <p class="text-xs text-slate-500">${BI.moneda(l.producto.precio)} cada uno · quedan ${BI.numero(l.producto.stock)}</p>
                </div>
                <button type="button" data-quitar aria-label="Quitar ${BI.escapar(l.producto.nombre)}" title="Quitar"
                    class="p-1.5 -mt-1 -mr-1 text-slate-400 hover:text-rose-600 hover:bg-rose-50 rounded-lg transition">
                    <i data-lucide="trash-2" class="w-4 h-4"></i></button>
            </div>
            <div class="flex items-center justify-between mt-3">
                <div class="flex items-center gap-1">
                    <button type="button" data-cambio="-1" aria-label="Quitar una unidad" class="w-9 h-9 border border-slate-200 rounded-lg text-lg text-slate-600 hover:bg-slate-100">−</button>
                    <input type="number" min="1" max="${l.producto.stock}" step="1" value="${l.cantidad}"
                        aria-label="Cantidad de ${BI.escapar(l.producto.nombre)}"
                        class="w-16 h-9 border border-slate-200 rounded-lg text-center outline-none focus:ring-2 focus:ring-indigo-500">
                    <button type="button" data-cambio="1" aria-label="Agregar una unidad" class="w-9 h-9 border border-slate-200 rounded-lg text-lg text-slate-600 hover:bg-slate-100">+</button>
                </div>
                <span data-subtotal class="text-base font-bold text-slate-800"></span>
            </div>
        </div>`).join('') || '<p class="py-8 text-center text-sm text-slate-500">Pulsa un producto de la lista para agregarlo.</p>';
    actualizarTotales();
    BI.refrescarIconos();
}

// Actualiza los importes sin redibujar las filas, para no perder el cursor.
function actualizarTotales() {
    for (const linea of carrito) {
        const fila = listaLineas.querySelector(`[data-linea="${linea.producto.id}"]`);
        const valida = cantidadValida(linea);
        fila.querySelector('[data-subtotal]').textContent = BI.moneda(centimos(linea) / 100);
        const campo = fila.querySelector('input');
        campo.classList.toggle('border-rose-400', !valida);
        campo.classList.toggle('text-rose-600', !valida);
    }
    const unidades = carrito.reduce((suma, l) => suma + (l.cantidad || 0), 0);
    document.getElementById('ventaUnidades').textContent = unidades === 1 ? '1 unidad' : `${BI.numero(unidades)} unidades`;
    document.getElementById('btnContinuar').disabled = !carrito.length;
    marcarElegidos();
    const aPagar = subtotalCarrito() - centimosDescuento();
    inputDescuento.classList.toggle('border-rose-400', aPagar < 0);
    textoTotal.textContent = BI.moneda(Math.max(aPagar, 0) / 100);
}

function carritoValido() {
    const invalida = carrito.find((l) => !cantidadValida(l));
    if (invalida) {
        alert(`Revisa la cantidad de «${invalida.producto.nombre}»: debe ser un número entero entre 1 y ${invalida.producto.stock}.`);
    }
    return carrito.length > 0 && !invalida;
}

async function guardarVenta() {
    if (!carritoValido()) return;
    if (centimosDescuento() < 0 || centimosDescuento() > subtotalCarrito()) {
        alert('El descuento debe estar entre 0 y el importe de la venta.');
        return;
    }
    if (selectMetodo.value === 'credito' && !selectCliente.value) {
        alert('Para vender al crédito elige el cliente que queda debiendo.');
        return;
    }

    // Se envían ids, cantidades y descuento: el servidor calcula precios y total.
    const datos = {
        cliente_id: selectCliente.value || null,
        metodo_pago: selectMetodo.value,
        descuento: (centimosDescuento() / 100).toFixed(2),
        lineas: carrito.map((l) => ({ producto_id: l.producto.id, cantidad: l.cantidad })),
    };
    try {
        const venta = await BI.conBotonOcupado(document.getElementById('btnGuardarVenta'),
            () => BI.api('/ventas', { metodo: 'POST', datos }));
        cerrarModalVenta();
        await ventaCambiada(venta); // Muestra el ticket.
    } catch (error) {
        alert(`No se pudo registrar la venta.\n\n${error.message}`);
    }
}

inputProducto.addEventListener('input', buscarProductos);
// Enter agrega el producto; los lectores de código de barras lo envían al final.
inputProducto.addEventListener('keydown', (evento) => {
    if (evento.key !== 'Enter') return;
    evento.preventDefault();
    const texto = normalizar(inputProducto.value);
    const exacto = productosDisponibles.find((p) => normalizar(p.sku) === texto);
    const producto = exacto || (texto && productosEncontrados()[0]);
    if (producto) agregarProducto(producto);
});
listaResultados.addEventListener('click', (evento) => {
    const id = evento.target.closest('[data-agregar]')?.dataset.agregar;
    if (id) agregarProducto(productosDisponibles.find((p) => p.id === id));
});
listaLineas.addEventListener('input', (evento) => {
    const id = evento.target.closest('[data-linea]').dataset.linea;
    carrito.find((l) => l.producto.id === id).cantidad = Number(evento.target.value);
    actualizarTotales();
});
listaLineas.addEventListener('click', (evento) => {
    const cambio = Number(evento.target.closest('[data-cambio]')?.dataset.cambio);
    if (cambio) {
        const fila = evento.target.closest('[data-linea]');
        const linea = carrito.find((l) => l.producto.id === fila.dataset.linea);
        linea.cantidad = Math.min(Math.max((linea.cantidad || 0) + cambio, 1), linea.producto.stock);
        fila.querySelector('input').value = linea.cantidad;
        actualizarTotales();
        return;
    }
    if (!evento.target.closest('[data-quitar]')) return;
    const id = evento.target.closest('[data-linea]').dataset.linea;
    carrito = carrito.filter((l) => l.producto.id !== id);
    pintarCarrito();
});
document.getElementById('formVenta').addEventListener('submit', (evento) => evento.preventDefault());
selectMetodo.addEventListener('change', mostrarAvisoPago);
buscarVenta.addEventListener('input', BI.demorar(cargarVentas));
filtroEstado.addEventListener('change', cargarVentas);
inputDescuento.addEventListener('input', actualizarTotales);
avisoPorCobrar.addEventListener('click', () => {
    filtroEstado.value = 'pendiente';
    cargarVentas();
    tablaVentas.scrollIntoView({ block: 'center' });
});
document.getElementById('btnExportar').addEventListener('click', exportarVentas);

// La campana enlaza a las ventas pendientes con ?estado=pendiente.
filtroEstado.value = new URLSearchParams(location.search).get('estado') || '';
if (filtroEstado.selectedIndex < 0) filtroEstado.value = '';
cargarResumen();
cargarVentas();
