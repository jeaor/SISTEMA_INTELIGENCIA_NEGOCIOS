// scripts/compras.js
// Proveedores y compras de mercadería (solo administrador). Una compra suma el
// stock de sus productos y actualiza su costo.

if (!BI.esAdmin()) BI.irA('index.html');
lucide.createIcons();

const tablaCompras = document.getElementById('tablaCompras');
const tablaProveedores = document.getElementById('tablaProveedores');
const COLUMNAS = 6;
const LIMITE = 200;

let proveedores = [];
let proveedoresCargados = false;
let compras = [];
let productos = [];
let lineas = []; // [{ producto, cantidad, costo }]

// ------------------------------------------------------------- Proveedores

async function cargarProveedores() {
    BI.filaEstado(tablaProveedores, 4, 'cargando');
    try {
        proveedores = await BI.api('/proveedores');
        proveedoresCargados = true;
    } catch (error) {
        const { titulo, detalle } = BI.mensajeCarga(error);
        BI.filaEstado(tablaProveedores, 4, 'error', titulo, detalle);
        return;
    }
    if (!proveedores.length) {
        BI.filaEstado(tablaProveedores, 4, 'vacio', 'Aún no hay proveedores', 'Agrega a quién le compras para poder registrar compras.');
        return;
    }
    tablaProveedores.innerHTML = proveedores.map((p) => `
        <tr class="hover:bg-slate-50">
            <td class="px-6 py-4 font-medium text-slate-800">${BI.escapar(p.nombre)}</td>
            <td class="px-6 py-4 text-slate-600">${BI.escapar(p.ruc || '—')}</td>
            <td class="px-6 py-4 text-slate-600">${BI.escapar(p.telefono || '—')}</td>
            <td class="px-6 py-4 text-right whitespace-nowrap">
                ${BI.botonSoloAdmin({ icono: 'pencil', titulo: 'Editar proveedor', accion: 'editarProveedor', argumento: p.id, colorHover: 'indigo' })}
                ${BI.botonSoloAdmin({ icono: 'trash-2', titulo: 'Eliminar proveedor', accion: 'eliminarProveedor', argumento: p.id })}
            </td>
        </tr>`).join('');
    BI.refrescarIconos();
}

// "opciones" cambia el título, el texto o lo que ocurre al guardar.
function editarProveedor(id, opciones = {}) {
    const p = proveedores.find((x) => x.id === id) || {};
    BI.formulario({
        titulo: id ? 'Editar proveedor' : 'Nuevo proveedor',
        campos: [
            { nombre: 'nombre', etiqueta: 'Nombre o razón social', valor: p.nombre, requerido: true, atributos: 'maxlength="150"' },
            { nombre: 'ruc', etiqueta: 'RUC (opcional)', valor: p.ruc, atributos: 'inputmode="numeric" pattern="[0-9]{11}" title="El RUC tiene 11 números" maxlength="11"' },
            { nombre: 'telefono', etiqueta: 'Teléfono (opcional)', valor: p.telefono, tipo: 'tel', atributos: 'maxlength="20"' },
        ],
        enviar: (datos) => BI.api(id ? `/proveedores/${id}` : '/proveedores', { metodo: id ? 'PUT' : 'POST', datos }),
        despues: () => Promise.all([cargarProveedores(), cargarCompras()]),
        ...opciones,
    });
}

async function eliminarProveedor(id) {
    if (!await BI.confirmar(`¿Eliminar al proveedor «${proveedores.find((p) => p.id === id).nombre}»?`)) return;
    try {
        await BI.api(`/proveedores/${id}`, { metodo: 'DELETE' });
        await cargarProveedores();
    } catch (error) {
        BI.avisar(error.message);
    }
}

// ----------------------------------------------------------------- Compras

async function cargarCompras() {
    BI.filaEstado(tablaCompras, COLUMNAS, 'cargando');
    try {
        compras = await BI.api(`/compras?limite=${LIMITE}`);
    } catch (error) {
        const { titulo, detalle } = BI.mensajeCarga(error);
        BI.filaEstado(tablaCompras, COLUMNAS, 'error', titulo, detalle);
        return;
    }
    if (!compras.length) {
        BI.filaEstado(tablaCompras, COLUMNAS, 'vacio', 'Aún no hay compras registradas', 'Pulsa «Nueva Compra» cuando recibas mercadería.');
        return;
    }
    tablaCompras.innerHTML = compras.map((c) => `
        <tr class="hover:bg-slate-50">
            <td class="px-6 py-4 text-slate-600 whitespace-nowrap">${BI.fecha(c.fecha)}</td>
            <td class="px-6 py-4 font-medium text-slate-800">${BI.escapar(c.proveedor)}</td>
            <td class="px-6 py-4 text-slate-600">${BI.escapar(c.comprobante || '—')}</td>
            <td class="px-6 py-4 text-slate-600">${c.lineas.map((l) => `${l.cantidad} × ${BI.escapar(l.producto)} (${BI.moneda(l.costo_unitario)})`).join('<br>')}</td>
            <td class="px-6 py-4 text-right font-medium text-slate-800">${BI.moneda(c.total)}</td>
            <td class="px-6 py-4 text-right">${BI.botonSoloAdmin({ icono: 'trash-2', titulo: 'Eliminar compra', accion: 'eliminarCompra', argumento: c.id })}</td>
        </tr>`).join('') + BI.filaLimite(COLUMNAS, compras.length, LIMITE);
    BI.refrescarIconos();
}

async function eliminarCompra(id) {
    const compra = compras.find((c) => c.id === id);
    if (!await BI.confirmar(`¿Eliminar la compra a «${compra.proveedor}» por ${BI.moneda(compra.total)}?\n\nSe restará del inventario lo que había sumado. El costo de los productos no cambia: si estaba mal, corrígelo en Inventario.`)) return;
    try {
        await BI.api(`/compras/${id}`, { metodo: 'DELETE' });
        await cargarCompras();
    } catch (error) {
        BI.avisar(error.message);
    }
}

async function exportarCompras() {
    let filas;
    try {
        filas = await BI.apiTodo('/compras');
    } catch (error) {
        BI.avisar(`No se pudo exportar.\n\n${error.message}`);
        return;
    }
    if (!filas.length) {
        BI.avisar('No hay compras para exportar.');
        return;
    }
    BI.descargarCsv(`compras_${BI.hoy()}.csv`, [
        { titulo: 'Fecha', valor: (c) => BI.fecha(c.fecha) },
        { titulo: 'Proveedor', valor: (c) => c.proveedor },
        { titulo: 'Comprobante', valor: (c) => c.comprobante || '' },
        { titulo: 'Productos', valor: (c) => c.lineas.map((l) => `${l.cantidad} x ${l.producto}`).join(', ') },
        { titulo: 'Total (S/)', valor: (c) => c.total.toFixed(2) },
    ], filas);
}

// ------------------------------------------------------------ Nueva compra

const modal = BI.crearModal('modalCompra', 'formCompra');
const compraProveedor = document.getElementById('compraProveedor');
const compraProducto = document.getElementById('compraProducto');
const compraResultados = document.getElementById('compraResultados');
const compraLineas = document.getElementById('compraLineas');
const compraTotal = document.getElementById('compraTotal');

// La compra se registra en dos pasos: 1. productos, 2. proveedor.
const mostrarPaso = (paso) => BI.mostrarPaso('modalCompra', paso, paso === 1 ? 'Productos que recibes' : 'Proveedor y factura');
BI.registrarAcciones({ cerrarModalCompra: () => modal.cerrar(), volverAlPaso1: () => mostrarPaso(1) });

function continuarAlProveedor() {
    // El navegador señala la cantidad o el costo que falte.
    if (!lineas.length || !document.getElementById('formCompra').reportValidity()) return;
    document.getElementById('compraResumen').innerHTML = lineas.map((l) => `
        <li class="py-2.5 flex justify-between gap-3">
            <span class="text-slate-700">${BI.numero(l.cantidad)} × ${BI.escapar(l.producto.nombre)}
                <span class="block text-xs text-slate-500">${BI.moneda(l.costo)} cada uno</span></span>
            <span class="font-medium text-slate-800 whitespace-nowrap">${BI.moneda(centimos(l) / 100)}</span>
        </li>`).join('');
    mostrarPaso(2);
    compraProveedor.focus();
}

async function abrirModalCompra() {
    if (!proveedores.length) {
        if (!proveedoresCargados) await cargarProveedores();
        if (!proveedoresCargados) {
            BI.avisar('No se pudieron cargar los proveedores.\n\nRevisa la conexión e inténtalo de nuevo.');
            return;
        }
    }
    if (!proveedores.length) {
        editarProveedor(undefined, {
            titulo: 'Antes de tu primera compra',
            texto: 'Registra a quién le compras la mercadería. Solo el nombre es obligatorio. Al guardar, seguirás con la compra.',
            informativo: true,
            boton: 'Guardar y continuar',
            despues: async () => {
                await cargarProveedores();
                if (proveedores.length) abrirModalCompra();
            },
        });
        return;
    }
    lineas = [];
    productos = [];
    productosCargados = false;
    compraProducto.value = '';
    compraProveedor.innerHTML = proveedores.map((p) => `<option value="${p.id}">${BI.escapar(p.nombre)}</option>`).join('');
    pintarLineas();
    buscarProducto();
    mostrarPaso(1);
    modal.abrir();
    try {
        productos = (await BI.apiTodo('/productos')).sort((a, b) => a.nombre.localeCompare(b.nombre, 'es'));
        productosCargados = true;
        buscarProducto();
        BI.enfocarConTeclado(compraProducto);
    } catch (error) {
        BI.avisar(BI.mensajeCarga(error).titulo);
    }
}

const normalizar = (texto) => texto.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase().trim();

const MAXIMO_RESULTADOS = 100;
let productosCargados = false;

// Sin texto devuelve todos, para elegir de la lista sin recordar el nombre.
function encontrados() {
    const texto = normalizar(compraProducto.value);
    return productos.filter((p) => normalizar(p.nombre).includes(texto) || normalizar(p.sku).includes(texto));
}

function buscarProducto() {
    const lista = encontrados();
    let aviso = '';
    if (!productosCargados) aviso = 'Cargando productos…';
    else if (!lista.length) aviso = 'Ningún producto coincide. Si es nuevo, créalo primero en Inventario con stock 0.';
    else if (lista.length > MAXIMO_RESULTADOS) {
        aviso = `Se muestran ${MAXIMO_RESULTADOS} de ${BI.numero(lista.length)}. Escribe parte del nombre para encontrar los demás.`;
    }
    compraResultados.innerHTML = lista.slice(0, MAXIMO_RESULTADOS).map((p) => `
        <button type="button" data-agregar="${p.id}"
            class="p-4 flex flex-col text-left bg-white border border-slate-200 rounded-xl hover:border-indigo-400 hover:bg-indigo-50 transition">
            <span class="font-medium text-slate-800">${BI.escapar(p.nombre)}</span>
            <span class="text-xs mt-0.5 ${p.stock <= p.stock_minimo ? 'text-amber-700 font-medium' : 'text-slate-500'}">${BI.escapar(p.sku)} · ${p.stock === 0 ? 'Agotado' : `Quedan ${BI.numero(p.stock)}`}</span>
            <span class="w-full mt-auto pt-3 flex items-center justify-between gap-2">
                <span class="text-sm text-slate-600">${p.costo === null ? 'Sin costo' : `Costo ${BI.moneda(p.costo)}`}</span>
                <span data-elegidos class="hidden px-2 py-0.5 rounded-full text-xs font-medium bg-indigo-600 text-white"></span>
            </span>
        </button>`).join('') + (aviso ? `<p class="col-span-full px-1 py-2 text-sm text-slate-500">${aviso}</p>` : '');
    marcarElegidos();
}

// Muestra en cada tarjeta cuántas unidades ya están en la compra.
function marcarElegidos() {
    compraResultados.querySelectorAll('[data-agregar]').forEach((tarjeta) => {
        const linea = lineas.find((l) => l.producto.id === tarjeta.dataset.agregar);
        const marca = tarjeta.querySelector('[data-elegidos]');
        marca.classList.toggle('hidden', !linea);
        marca.textContent = `${linea?.cantidad || 0} en la compra`;
    });
}

function agregarLinea(producto) {
    const linea = lineas.find((l) => l.producto.id === producto.id);
    if (linea) linea.cantidad = String(Number(linea.cantidad) + 1);
    else lineas.push({ producto, cantidad: '1', costo: producto.costo?.toFixed(2) ?? '' });
    pintarLineas();
    // Sin búsqueda no se redibuja la lista, para no perder el lugar.
    if (compraProducto.value) {
        compraProducto.value = '';
        buscarProducto();
    }
    BI.enfocarConTeclado(compraProducto);
}

function pintarLineas() {
    const campo = 'h-9 border border-slate-200 rounded-lg outline-none focus:ring-2 focus:ring-indigo-500';
    const boton = 'w-9 h-9 border border-slate-200 rounded-lg text-lg text-slate-600 hover:bg-slate-100';
    compraLineas.innerHTML = lineas.map((l) => `
        <div data-linea="${l.producto.id}" class="p-4 bg-white border border-slate-200 rounded-xl text-sm">
            <div class="flex items-start justify-between gap-3">
                <p class="font-medium text-slate-800">${BI.escapar(l.producto.nombre)}</p>
                <button type="button" data-quitar aria-label="Quitar ${BI.escapar(l.producto.nombre)}" title="Quitar"
                    class="p-1.5 -mt-1 -mr-1 text-slate-400 hover:text-rose-600 hover:bg-rose-50 rounded-lg transition"><i data-lucide="trash-2" class="w-4 h-4"></i></button>
            </div>
            <div class="flex items-end justify-between gap-3 mt-2">
                <div>
                    <label for="cantidad_${l.producto.id}" class="block text-xs text-slate-500 mb-1">Cantidad</label>
                    <div class="flex items-center gap-1">
                        <button type="button" data-cambio="-1" aria-label="Quitar una unidad" class="${boton}">−</button>
                        <input id="cantidad_${l.producto.id}" name="cantidad" type="number" min="1" max="100000" step="1" required value="${l.cantidad}" class="w-16 text-center ${campo}">
                        <button type="button" data-cambio="1" aria-label="Agregar una unidad" class="${boton}">+</button>
                    </div>
                </div>
                <div>
                    <label for="costo_${l.producto.id}" class="block text-xs text-slate-500 mb-1">Costo por unidad (S/)</label>
                    <input id="costo_${l.producto.id}" name="costo" type="number" min="0" step="0.01" required placeholder="0.00" value="${l.costo}" class="w-28 px-2 text-right ${campo}">
                </div>
            </div>
            <p data-subtotal class="mt-3 text-right text-base font-bold text-slate-800"></p>
        </div>`).join('') || '<p class="py-8 text-center text-sm text-slate-500">Pulsa un producto de la lista para agregarlo.</p>';
    sumar();
    BI.refrescarIconos();
}

// Se calcula en céntimos para no arrastrar errores de decimales.
const centimos = (l) => Math.round(Number(l.costo) * 100) * Number(l.cantidad);

// Actualiza los importes sin redibujar las filas, para no perder el cursor.
function sumar() {
    for (const l of lineas) {
        compraLineas.querySelector(`[data-linea="${l.producto.id}"] [data-subtotal]`).textContent = BI.moneda(centimos(l) / 100);
    }
    const unidades = lineas.reduce((s, l) => s + Number(l.cantidad), 0);
    document.getElementById('compraUnidades').textContent = unidades === 1 ? '1 unidad' : `${BI.numero(unidades)} unidades`;
    document.getElementById('btnContinuar').disabled = !lineas.length;
    compraTotal.textContent = BI.moneda(lineas.reduce((s, l) => s + centimos(l), 0) / 100);
    marcarElegidos();
}

async function guardarCompra() {
    if (!lineas.length || !document.getElementById('formCompra').reportValidity()) return;
    const datos = {
        proveedor_id: compraProveedor.value,
        comprobante: document.getElementById('compraComprobante').value,
        lineas: lineas.map((l) => ({ producto_id: l.producto.id, cantidad: Number(l.cantidad), costo_unitario: l.costo })),
    };
    try {
        await BI.conBotonOcupado(document.getElementById('btnGuardarCompra'), () => BI.api('/compras', { metodo: 'POST', datos }));
        modal.cerrar();
        await cargarCompras();
    } catch (error) {
        BI.avisar(`No se pudo registrar la compra.\n\n${error.message}`);
    }
}

compraProducto.addEventListener('input', buscarProducto);
compraProducto.addEventListener('keydown', (evento) => {
    if (evento.key !== 'Enter') return;
    evento.preventDefault();
    const texto = normalizar(compraProducto.value);
    const producto = productos.find((p) => normalizar(p.sku) === texto) || (texto && encontrados()[0]);
    if (producto) agregarLinea(producto);
});
compraResultados.addEventListener('click', (evento) => {
    const id = evento.target.closest('[data-agregar]')?.dataset.agregar;
    if (id) agregarLinea(productos.find((p) => p.id === id));
});
compraLineas.addEventListener('input', (evento) => {
    const id = evento.target.closest('[data-linea]').dataset.linea;
    lineas.find((l) => l.producto.id === id)[evento.target.name] = evento.target.value;
    sumar();
});
compraLineas.addEventListener('click', (evento) => {
    const cambio = Number(evento.target.closest('[data-cambio]')?.dataset.cambio);
    if (cambio) {
        const fila = evento.target.closest('[data-linea]');
        const linea = lineas.find((l) => l.producto.id === fila.dataset.linea);
        linea.cantidad = String(Math.max(Number(linea.cantidad) + cambio, 1));
        fila.querySelector('[name="cantidad"]').value = linea.cantidad;
        sumar();
        return;
    }
    if (!evento.target.closest('[data-quitar]')) return;
    const id = evento.target.closest('[data-linea]').dataset.linea;
    lineas = lineas.filter((l) => l.producto.id !== id);
    pintarLineas();
});
document.getElementById('formCompra').addEventListener('submit', (evento) => evento.preventDefault());

if (BI.esAdmin()) {
    cargarProveedores();
    cargarCompras();
}
