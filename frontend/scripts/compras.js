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
let compras = [];
let productos = [];
let lineas = []; // [{ producto, cantidad, costo }]

// ------------------------------------------------------------- Proveedores

async function cargarProveedores() {
    BI.filaEstado(tablaProveedores, 4, 'cargando');
    try {
        proveedores = await BI.api('/proveedores');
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
                ${BI.botonSoloAdmin({ icono: 'pencil', titulo: 'Editar proveedor', alPulsar: `editarProveedor('${p.id}')`, colorHover: 'indigo' })}
                ${BI.botonSoloAdmin({ icono: 'trash-2', titulo: 'Eliminar proveedor', alPulsar: `eliminarProveedor('${p.id}')` })}
            </td>
        </tr>`).join('');
    BI.refrescarIconos();
}

function editarProveedor(id) {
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
    });
}

async function eliminarProveedor(id) {
    if (!confirm(`¿Eliminar al proveedor «${proveedores.find((p) => p.id === id).nombre}»?`)) return;
    try {
        await BI.api(`/proveedores/${id}`, { metodo: 'DELETE' });
        await cargarProveedores();
    } catch (error) {
        alert(error.message);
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
            <td class="px-6 py-4 text-right">${BI.botonSoloAdmin({ icono: 'trash-2', titulo: 'Eliminar compra', alPulsar: `eliminarCompra('${c.id}')` })}</td>
        </tr>`).join('') + BI.filaLimite(COLUMNAS, compras.length, LIMITE);
    BI.refrescarIconos();
}

async function eliminarCompra(id) {
    const compra = compras.find((c) => c.id === id);
    if (!confirm(`¿Eliminar la compra a «${compra.proveedor}» por ${BI.moneda(compra.total)}?\n\nSe restará del inventario lo que había sumado. El costo de los productos no cambia: si estaba mal, corrígelo en Inventario.`)) return;
    try {
        await BI.api(`/compras/${id}`, { metodo: 'DELETE' });
        await cargarCompras();
    } catch (error) {
        alert(error.message);
    }
}

async function exportarCompras() {
    let filas;
    try {
        filas = await BI.apiTodo('/compras');
    } catch (error) {
        alert(`No se pudo exportar.\n\n${error.message}`);
        return;
    }
    if (!filas.length) {
        alert('No hay compras para exportar.');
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

async function abrirModalCompra() {
    if (!proveedores.length) {
        alert('Primero agrega un proveedor.');
        editarProveedor();
        return;
    }
    lineas = [];
    productos = [];
    productosCargados = false;
    compraProducto.value = '';
    compraProveedor.innerHTML = proveedores.map((p) => `<option value="${p.id}">${BI.escapar(p.nombre)}</option>`).join('');
    pintarLineas();
    buscarProducto();
    modal.abrir();
    try {
        productos = await BI.apiTodo('/productos');
        productosCargados = true;
        buscarProducto();
        compraProducto.focus();
    } catch (error) {
        alert(BI.mensajeCarga(error).titulo);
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
        <button type="button" data-agregar="${p.id}" class="w-full px-3 py-2 text-left text-sm hover:bg-indigo-50">
            <span class="block font-medium text-slate-800">${BI.escapar(p.nombre)}</span>
            <span class="block text-xs text-slate-500">${BI.escapar(p.sku)} · stock ${BI.numero(p.stock)}</span>
        </button>`).join('') + (aviso ? `<p class="px-3 py-2 text-sm text-slate-500">${aviso}</p>` : '');
}

function agregarLinea(producto) {
    if (!lineas.some((l) => l.producto.id === producto.id)) {
        lineas.push({ producto, cantidad: '1', costo: producto.costo?.toFixed(2) ?? '' });
        pintarLineas();
    }
    compraProducto.value = '';
    buscarProducto();
    compraLineas.querySelector(`[data-linea="${producto.id}"] input`).select();
}

function pintarLineas() {
    const campo = 'w-full px-2 py-1.5 border border-slate-200 rounded-lg outline-none focus:ring-2 focus:ring-indigo-500';
    compraLineas.innerHTML = lineas.map((l) => `
        <div data-linea="${l.producto.id}" class="px-4 py-3 text-sm">
            <div class="flex justify-between gap-3">
                <p class="font-medium text-slate-800">${BI.escapar(l.producto.nombre)}</p>
                <button type="button" data-quitar aria-label="Quitar ${BI.escapar(l.producto.nombre)}" title="Quitar" class="text-slate-400 hover:text-rose-600"><i data-lucide="trash-2" class="w-4 h-4"></i></button>
            </div>
            <div class="grid grid-cols-2 gap-3 mt-2">
                <label class="text-xs text-slate-500">Cantidad
                    <input name="cantidad" type="number" min="1" max="100000" step="1" required value="${l.cantidad}" class="${campo}"></label>
                <label class="text-xs text-slate-500">Costo por unidad (S/)
                    <input name="costo" type="number" min="0" step="0.01" required value="${l.costo}" class="${campo}"></label>
            </div>
        </div>`).join('') || '<p class="px-4 py-6 text-center text-sm text-slate-500">Aún no agregaste productos.</p>';
    sumar();
    BI.refrescarIconos();
}

function sumar() {
    const total = lineas.reduce((s, l) => s + Math.round(Number(l.costo) * 100) * Number(l.cantidad), 0);
    compraTotal.textContent = BI.moneda(total / 100);
}

async function guardarCompra() {
    if (!lineas.length) {
        alert('Agrega al menos un producto.');
        return;
    }
    if (!document.getElementById('formCompra').reportValidity()) return;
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
        alert(`No se pudo registrar la compra.\n\n${error.message}`);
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
