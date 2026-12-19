// scripts/ventas.js
// Registro de ventas: KPIs, flujo diario, historial con búsqueda y filtros,
// y registro de nuevas ventas. El detalle de cada venta está en ticket.js.

lucide.createIcons();

const tablaVentas = document.getElementById('tablaVentas');
const graficoFlujo = document.getElementById('graficoFlujo');
const buscarVenta = document.getElementById('buscarVenta');
const filtroEstado = document.getElementById('filtroEstado');
const filtroDesde = document.getElementById('filtroDesde');
const filtroHasta = document.getElementById('filtroHasta');
const btnLimpiarFechas = document.getElementById('btnLimpiarFechas');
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
    if (filtroDesde.value) filtros.desde = filtroDesde.value;
    if (filtroHasta.value) filtros.hasta = filtroHasta.value;
    return filtros;
}

async function cargarVentas() {
    const filtros = filtrosActuales();
    btnLimpiarFechas.classList.toggle('hidden', !filtros.desde && !filtros.hasta);
    if (filtros.desde && filtros.hasta && filtros.desde > filtros.hasta) {
        BI.filaEstado(tablaVentas, COLUMNAS, 'vacio', 'Revisa las fechas',
            'La fecha «Desde» no puede ser posterior a «Hasta».');
        return;
    }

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
            filtrando ? 'Prueba con otro término, estado o rango de fechas.' : 'Pulsa «Nueva Venta» para registrar la primera.');
        return;
    }

    tablaVentas.innerHTML = ventasMostradas.map((v) => `
        <tr class="hover:bg-slate-50 ${v.estado === 'anulado' ? 'opacity-60' : ''}">
            <td class="px-6 py-4 font-mono text-xs text-slate-600 whitespace-nowrap" title="${v.id}">${v.codigo}</td>
            <td class="px-6 py-4">
                <p class="font-medium text-slate-800">${BI.escapar(v.cliente || 'Público general')}${v.cliente_dni ? `<span class="ml-2 text-xs font-normal text-slate-400">DNI ${BI.escapar(v.cliente_dni)}</span>` : ''}</p>
                <p class="text-xs text-slate-400">${BI.escapar(v.lineas.map((l) => `${l.cantidad} × ${l.producto}`).join(', '))}</p>
            </td>
            <td class="px-6 py-4 text-slate-600">${BI.fecha(v.fecha)}</td>
            <td class="px-6 py-4 text-slate-600">${BI.metodoPago(v.metodo_pago)}</td>
            <td class="px-6 py-4">${BI.insigniaEstado(v.estado)}</td>
            <td class="px-6 py-4 text-right font-medium text-slate-800">${BI.moneda(v.total)}
                ${v.saldo ? `<p class="text-xs font-normal text-amber-700">Debe ${BI.moneda(v.saldo)}</p>` : ''}</td>
            <td class="px-6 py-4 text-right">
                <button data-al-pulsar="verVentaPorId" data-argumento="${v.id}" title="Ver ticket y opciones" aria-label="Ver ticket y opciones de ${v.codigo}"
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
        BI.avisar(`No se pudo exportar.\n\n${error.message}`);
        return;
    }
    if (!filas.length) {
        BI.avisar('No hay ventas para exportar.');
        return;
    }
    BI.descargarCsv(`ventas_${BI.hoy()}.csv`, [
        { titulo: 'Código', valor: (v) => v.codigo },
        { titulo: 'Fecha', valor: (v) => BI.fecha(v.fecha) },
        { titulo: 'Cliente', valor: (v) => v.cliente || 'Público general' },
        { titulo: 'DNI', valor: (v) => v.cliente_dni || '' },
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
const inputDocumento = document.getElementById('ventaDocumento');
const resultadoCliente = document.getElementById('ventaClienteResultado');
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
const mostrarPaso = (paso) => BI.mostrarPaso('modalVenta', paso, paso === 1 ? 'Elige los productos' : 'Cliente y pago');
BI.registrarAcciones({
    volverAlPaso1: () => mostrarPaso(1),
    verVentaPorId: (id) => verVenta(ventasMostradas.find((v) => v.id === id)),
});

function continuarAlPago() {
    if (!carritoValido()) return;
    document.getElementById('ventaResumen').innerHTML = carrito.map((l) => `
        <li class="py-2.5 flex justify-between gap-3">
            <span class="text-slate-700">${l.cantidad} × ${BI.escapar(l.producto.nombre)}</span>
            <span class="font-medium text-slate-800 whitespace-nowrap">${BI.moneda(centimos(l) / 100)}</span>
        </li>`).join('');
    mostrarPaso(2);
    BI.enfocarConTeclado(inputDocumento);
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
    reiniciarClienteVenta();
    textoStock.textContent = 'Cargando productos…';
    try {
        const productos = await BI.apiTodo('/productos');

        // Primero los que se pueden vender; los agotados quedan al final.
        productosDisponibles = productos.sort((a, b) => (a.stock === 0) - (b.stock === 0) || a.nombre.localeCompare(b.nombre, 'es'));
        productosCargados = true;
        textoStock.textContent = '';
        buscarProductos();
        BI.enfocarConTeclado(inputProducto);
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
            <p class="mt-1">Busca o registra arriba al cliente que queda debiendo. Cuando pague todo o una parte, regístralo desde el ticket de la venta con «Cobrar».</p>`);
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
    BI.enfocarConTeclado(inputProducto);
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
        BI.avisar(`Revisa la cantidad de «${invalida.producto.nombre}»: debe ser un número entero entre 1 y ${invalida.producto.stock}.`);
    }
    return carrito.length > 0 && !invalida;
}

// ---------------------------------------------------- Cliente de la venta
//
// Se identifica al cliente que está comprando por su DNI o su celular. Si no
// está registrado, se registra aquí mismo (la página Clientes solo los
// consulta y corrige). Sin cliente, la venta es para «Público general».

let clienteVenta = null; // cliente elegido para esta venta

// DNI: 8 dígitos. Celular: 9 dígitos que empiezan con 9 (con o sin +51).
function leerDocumento(texto) {
    const digitos = texto.replace(/[\s\-.]/g, '').replace(/^\+?51(?=9\d{8}$)/, '');
    if (/^\d{8}$/.test(digitos)) return { dni: digitos };
    if (/^9\d{8}$/.test(digitos)) return { celular: digitos };
    return null;
}

function reiniciarClienteVenta() {
    clienteVenta = null;
    inputDocumento.value = '';
    resultadoCliente.innerHTML = '';
}

function pintarResultado(html) {
    resultadoCliente.innerHTML = html;
    BI.refrescarIconos();
}

function tarjetaCliente(c) {
    const datos = [c.dni && `DNI ${c.dni}`, c.telefono && `Cel. ${c.telefono}`].filter(Boolean).join(' · ');
    return `
        <div class="flex items-center gap-3 p-3 rounded-xl border border-emerald-200 bg-emerald-50">
            <i data-lucide="user-check" class="w-5 h-5 text-emerald-600 shrink-0"></i>
            <div class="flex-1 min-w-0">
                <p class="text-sm font-medium text-slate-800 truncate">${BI.escapar(c.nombre)}</p>
                <p class="text-xs text-slate-500">${BI.escapar(datos)}${c.deuda ? ` · <span class="text-amber-700 font-medium">Debe ${BI.moneda(c.deuda)}</span>` : ''}</p>
            </div>
            <button type="button" data-al-pulsar="quitarClienteVenta" class="text-xs font-medium text-slate-500 hover:text-rose-600">Quitar</button>
        </div>`;
}

function elegirClienteVenta(cliente) {
    clienteVenta = cliente;
    inputDocumento.value = cliente.dni || cliente.telefono || '';
    pintarResultado(tarjetaCliente(cliente));
}

function quitarClienteVenta() {
    reiniciarClienteVenta();
    BI.enfocarConTeclado(inputDocumento);
}

const clasesCampo = 'block w-full px-3 py-2 border border-slate-200 rounded-lg focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 outline-none text-sm bg-white';

function formularioNuevoCliente(dato) {
    const mensaje = dato.dni ? `No hay ningún cliente con el DNI ${dato.dni}.` : `No hay ningún cliente con el celular ${dato.celular}.`;
    pintarResultado(`
        <div id="nuevoClienteVenta" class="p-4 rounded-xl border border-indigo-100 bg-indigo-50/50 space-y-3">
            <p class="text-sm text-slate-700"><span class="font-medium">${BI.escapar(mensaje)}</span> Regístralo para su boleta:</p>
            <div>
                <label for="nuevoNombre" class="block text-xs font-medium text-slate-600 mb-1">Nombre completo *</label>
                <input id="nuevoNombre" type="text" maxlength="150" autocomplete="off" class="${clasesCampo}">
                <p id="avisoNombre" class="mt-1 text-xs text-slate-500"></p>
            </div>
            <div class="grid grid-cols-2 gap-3">
                <div>
                    <label for="nuevoDni" class="block text-xs font-medium text-slate-600 mb-1">DNI</label>
                    <input id="nuevoDni" type="text" inputmode="numeric" maxlength="8" autocomplete="off" value="${BI.escapar(dato.dni || '')}" class="${clasesCampo}">
                </div>
                <div>
                    <label for="nuevoCelular" class="block text-xs font-medium text-slate-600 mb-1">Celular</label>
                    <input id="nuevoCelular" type="tel" maxlength="20" autocomplete="off" value="${BI.escapar(dato.celular || '')}" class="${clasesCampo}">
                </div>
            </div>
            <div class="flex justify-end gap-2">
                <button type="button" data-al-pulsar="quitarClienteVenta" class="px-3 py-2 text-sm font-medium text-slate-600 hover:bg-slate-100 rounded-lg transition">Cancelar</button>
                <button type="button" id="btnRegistrarCliente" data-al-pulsar="registrarClienteVenta" class="px-3 py-2 text-sm font-medium text-white bg-indigo-600 hover:bg-indigo-700 rounded-lg transition shadow-sm">Registrar cliente</button>
            </div>
        </div>`);
    document.getElementById('nuevoNombre').focus();
    completarNombrePorDni();
}

// Nombre según el DNI (servicio externo, a través del servidor). Es solo una
// ayuda: si falla, el nombre se escribe a mano. Se recuerdan los ya encontrados
// para no gastar otra consulta.
const nombresPorDni = new Map();

async function completarNombrePorDni() {
    const campoNombre = document.getElementById('nuevoNombre');
    const campoDni = document.getElementById('nuevoDni');
    const aviso = document.getElementById('avisoNombre');
    const dni = campoDni.value.trim();

    // Si cambió el DNI, el nombre traído para el anterior ya no corresponde.
    if (campoNombre.dataset.traido && campoNombre.value === campoNombre.dataset.traido) campoNombre.value = '';
    delete campoNombre.dataset.traido;
    aviso.textContent = '';
    if (!/^\d{8}$/.test(dni) || campoNombre.value.trim()) return;

    aviso.textContent = 'Buscando el nombre… También puedes escribirlo.';
    let consulta = nombresPorDni.get(dni);
    if (!consulta) {
        try {
            consulta = await BI.api(`/clientes/consulta-dni/${dni}`);
        } catch {
            consulta = { estado: 'no_disponible' };
        }
        if (consulta.estado === 'encontrado') nombresPorDni.set(dni, consulta);
    }
    // Mientras tanto se pudo cerrar el formulario o cambiar el DNI.
    if (!campoNombre.isConnected || campoDni.value.trim() !== dni) return;
    if (campoNombre.value.trim()) {
        aviso.textContent = ''; // Ya lo escribieron a mano: se respeta.
        return;
    }
    if (consulta.estado === 'encontrado') {
        campoNombre.value = consulta.nombre;
        campoNombre.dataset.traido = consulta.nombre;
    }
    aviso.textContent = {
        encontrado: 'Nombre encontrado por DNI. Verifícalo antes de registrar.',
        no_encontrado: 'No se encontró el nombre de ese DNI. Escríbelo a mano.',
        no_disponible: 'La búsqueda de nombres no está disponible ahora. Escríbelo a mano.',
    }[consulta.estado] || '';
}

let documentoBuscando = null; // una búsqueda a la vez (Enter y automática pueden coincidir)

async function buscarClienteVenta() {
    const texto = inputDocumento.value.trim();
    if (documentoBuscando) return; // al terminar se revisa si el documento cambió
    clienteVenta = null;
    if (!texto) {
        resultadoCliente.innerHTML = '';
        return;
    }
    const dato = leerDocumento(texto);
    if (!dato) {
        pintarResultado(`<p class="text-sm text-amber-700">Escribe un DNI de 8 dígitos o un celular de 9 dígitos que empiece con 9.</p>`);
        return;
    }
    let encontrados;
    documentoBuscando = texto;
    try {
        encontrados = await BI.conBotonOcupado(document.getElementById('btnBuscarCliente'),
            () => BI.api(`/clientes?${new URLSearchParams({ ...dato, limite: 20 })}`), 'Buscando…');
    } catch (error) {
        if (inputDocumento.value.trim() !== texto) return buscarDniCompleto();
        pintarResultado(`<p class="text-sm text-rose-600">No se pudo buscar al cliente. ${BI.escapar(error.message)}</p>`);
        return;
    } finally {
        documentoBuscando = null;
    }
    // Si mientras tanto cambió el documento o se cerró la venta, ya no corresponde.
    if (inputDocumento.value.trim() !== texto) return buscarDniCompleto();
    if (encontrados.length === 1) {
        elegirClienteVenta(encontrados[0]);
    } else if (encontrados.length > 1) {
        // Un mismo celular puede estar en varias personas (por ejemplo, una familia).
        clientesEncontrados = encontrados;
        pintarResultado(`
            <p class="text-sm text-slate-600 mb-2">Hay ${encontrados.length} clientes con ese celular. Elige quién compra:</p>
            <div class="space-y-2">${encontrados.map((c) => `
                <button type="button" data-al-pulsar="elegirClienteEncontrado" data-argumento="${c.id}"
                    class="w-full text-left px-3 py-2 rounded-lg border border-slate-200 hover:border-indigo-300 hover:bg-indigo-50 text-sm transition">
                    <span class="font-medium text-slate-800">${BI.escapar(c.nombre)}</span>
                    <span class="text-xs text-slate-400">${c.dni ? `DNI ${BI.escapar(c.dni)}` : 'Sin DNI'}</span>
                </button>`).join('')}
            </div>`);
    } else {
        formularioNuevoCliente(dato);
    }
}

let clientesEncontrados = [];

async function registrarClienteVenta() {
    const valor = (id) => document.getElementById(id).value.trim();
    const datos = { nombre: valor('nuevoNombre'), dni: valor('nuevoDni') || null, telefono: valor('nuevoCelular') || null };
    if (!datos.nombre) {
        BI.avisar('Escribe el nombre del cliente.');
        document.getElementById('nuevoNombre').focus();
        return;
    }
    if (datos.dni && !/^\d{8}$/.test(datos.dni)) {
        BI.avisar('El DNI debe tener 8 dígitos.');
        document.getElementById('nuevoDni').focus();
        return;
    }
    try {
        const cliente = await BI.conBotonOcupado(document.getElementById('btnRegistrarCliente'),
            () => BI.api('/clientes', { metodo: 'POST', datos }), 'Registrando…');
        elegirClienteVenta(cliente);
        BI.avisar(`Cliente registrado: ${cliente.nombre}`, 'exito');
    } catch (error) {
        BI.avisar(`No se pudo registrar al cliente.\n\n${error.message}`);
    }
}

// Antes de vender: si se escribió un DNI o celular, debe haberse buscado (y,
// si era nuevo, registrado). Así nunca se vende «a nombre de nadie» por error.
function clienteListoParaVender() {
    if (clienteVenta || !inputDocumento.value.trim()) return true;
    if (document.getElementById('nuevoClienteVenta')) {
        BI.avisar('Termina de registrar al cliente.\n\nPulsa «Registrar cliente», o «Cancelar» para vender a Público general.');
    } else {
        BI.avisar('Pulsa «Buscar» para identificar al cliente.\n\nO borra el DNI o celular para vender a Público general.');
    }
    return false;
}

BI.registrarAcciones({
    quitarClienteVenta,
    elegirClienteEncontrado: (id) => elegirClienteVenta(clientesEncontrados.find((c) => c.id === id)),
});

// Enter busca (y en el formulario de cliente nuevo, lo registra) sin enviar la venta.
inputDocumento.addEventListener('keydown', (evento) => {
    if (evento.key !== 'Enter') return;
    evento.preventDefault();
    buscarClienteVenta();
});
// Al completar un DNI se busca solo. Los que empiezan con 9 (o 519) pueden ser
// un celular a medio escribir: esos se buscan con Enter o «Buscar».
const buscarDniCompleto = BI.demorar(() => {
    const texto = inputDocumento.value.trim();
    if (/^\d{8}$/.test(texto) && !/^(51)?9/.test(texto) && !clienteVenta && !resultadoCliente.innerHTML) buscarClienteVenta();
}, 400);
inputDocumento.addEventListener('input', () => {
    if (clienteVenta || resultadoCliente.innerHTML) {
        clienteVenta = null;
        resultadoCliente.innerHTML = '';
    }
    buscarDniCompleto();
});
// Si se corrige o agrega el DNI en el formulario de cliente nuevo, se busca su nombre.
resultadoCliente.addEventListener('input', (evento) => {
    if (evento.target.id === 'nuevoDni') completarNombrePorDni();
});
resultadoCliente.addEventListener('keydown', (evento) => {
    if (evento.key !== 'Enter' || evento.target.tagName !== 'INPUT') return;
    evento.preventDefault();
    registrarClienteVenta();
});

async function guardarVenta() {
    if (!carritoValido()) return;
    if (centimosDescuento() < 0 || centimosDescuento() > subtotalCarrito()) {
        BI.avisar('El descuento debe estar entre 0 y el importe de la venta.');
        return;
    }
    if (!clienteListoParaVender()) return;
    if (selectMetodo.value === 'credito' && !clienteVenta) {
        BI.avisar('Para vender al crédito busca o registra al cliente que queda debiendo.');
        BI.enfocarConTeclado(inputDocumento);
        return;
    }

    // Se envían ids, cantidades y descuento: el servidor calcula precios y total.
    const datos = {
        cliente_id: clienteVenta?.id || null,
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
        BI.avisar(`No se pudo registrar la venta.\n\n${error.message}`);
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
filtroDesde.addEventListener('change', cargarVentas);
filtroHasta.addEventListener('change', cargarVentas);
// Quita solo las fechas: el buscador y el estado se conservan.
btnLimpiarFechas.addEventListener('click', () => {
    filtroDesde.value = '';
    filtroHasta.value = '';
    cargarVentas();
    filtroDesde.focus();
});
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
