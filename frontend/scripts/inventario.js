// scripts/inventario.js
// Control de inventario: KPIs, listado con búsqueda y categoría, alta de
// productos, precio y costo, movimientos de stock con historial y eliminación.

lucide.createIcons();

const tablaProductos = document.getElementById('tablaProductos');
const buscarProducto = document.getElementById('buscarProducto');
const filtroCategoria = document.getElementById('filtroCategoria');
const selectCategoriaModal = document.getElementById('prodCategoria');
const COLUMNAS = 7;
const LIMITE = 1000;

let productosMostrados = [];
let categorias = [];

async function cargarResumen() {
    try {
        const r = await BI.api('/productos/resumen');
        BI.ponerKpi('kpiTotal', BI.numero(r.total_productos));
        BI.ponerKpi('kpiStockBajo', BI.numero(r.stock_bajo));
        BI.ponerKpi('kpiValor', BI.moneda(r.valor_inventario));
        BI.ponerKpi('kpiAgotados', BI.numero(r.agotados));
    } catch {
        // La tabla ya muestra el mensaje de error de conexión.
    }
}

async function cargarCategorias() {
    try {
        categorias = await BI.api('/categorias');
    } catch {
        // Sin conexión: los selectores se quedan con la opción por defecto.
        return;
    }
    // Conserva lo que el usuario tenía elegido al reconstruir los selectores.
    const filtroActual = filtroCategoria.value;
    const modalActual = selectCategoriaModal.value;
    const opciones = categorias.map((c) => `<option value="${c.id}">${BI.escapar(c.nombre)}</option>`).join('');
    filtroCategoria.innerHTML = '<option value="">Todas las categorías</option>' + opciones;
    selectCategoriaModal.innerHTML = '<option value="">Sin categoría</option>' + opciones;
    filtroCategoria.value = filtroActual;
    selectCategoriaModal.value = modalActual;
    document.getElementById('editarCategoria').innerHTML = selectCategoriaModal.innerHTML;
    pintarListaCategorias();
}

function pintarListaCategorias() {
    const lista = document.getElementById('listaCategorias');
    lista.innerHTML = categorias.length
        ? categorias.map((c) => `<span class="px-2 py-1 rounded-full text-xs font-medium bg-indigo-50 text-indigo-700">${BI.escapar(c.nombre)}</span>`).join('')
        : '<span class="text-xs text-slate-400">Aún no hay categorías.</span>';
}

function estadoStock(p) {
    if (p.stock === 0) return '<span class="px-2 py-1 rounded-full text-xs font-medium bg-rose-50 text-rose-700">Agotado</span>';
    if (p.stock <= p.stock_minimo) return '<span class="px-2 py-1 rounded-full text-xs font-medium bg-amber-50 text-amber-700">Stock bajo</span>';
    return '<span class="px-2 py-1 rounded-full text-xs font-medium bg-emerald-50 text-emerald-700">Disponible</span>';
}

// Ganancia por unidad y margen sobre el precio. El costo solo llega al administrador.
function textoMargen(precio, costo) {
    const ganancia = precio - costo;
    return `${BI.moneda(ganancia)} por unidad (${Math.round((ganancia / precio) * 100)}%)`;
}

function detalleCosto(p) {
    if (!BI.esAdmin()) return '';
    if (p.costo === null) return '<p class="text-xs text-amber-700">Sin costo registrado</p>';
    return `<p class="text-xs ${p.costo > p.precio ? 'text-rose-600' : 'text-slate-500'}">Costo ${BI.moneda(p.costo)} · gana ${textoMargen(p.precio, p.costo)}</p>`;
}

function filtrosActuales() {
    const filtros = {};
    if (buscarProducto.value.trim()) filtros.buscar = buscarProducto.value.trim();
    if (filtroCategoria.value) filtros.categoria_id = filtroCategoria.value;
    return filtros;
}

async function cargarProductos() {
    const filtros = filtrosActuales();

    BI.filaEstado(tablaProductos, COLUMNAS, 'cargando');
    try {
        productosMostrados = await BI.api(`/productos?${new URLSearchParams({ ...filtros, limite: LIMITE })}`);
    } catch (error) {
        const { titulo, detalle } = BI.mensajeCarga(error);
        BI.filaEstado(tablaProductos, COLUMNAS, 'error', titulo, detalle);
        return;
    }

    if (!productosMostrados.length) {
        const filtrando = Object.keys(filtros).length > 0;
        BI.filaEstado(tablaProductos, COLUMNAS, 'vacio',
            filtrando ? 'Ningún producto coincide con la búsqueda' : 'Aún no hay productos registrados',
            filtrando ? 'Prueba con otro término o categoría.' : 'Pulsa «Agregar Producto» para crear el primero.');
        return;
    }

    tablaProductos.innerHTML = productosMostrados.map((p) => `
        <tr class="hover:bg-slate-50">
            <td class="px-6 py-4 font-mono text-xs text-slate-600">${BI.escapar(p.sku)}</td>
            <td class="px-6 py-4">
                <p class="font-medium text-slate-800">${BI.escapar(p.nombre)}</p>
                ${p.descripcion ? `<p class="text-xs text-slate-400">${BI.escapar(p.descripcion)}</p>` : ''}
            </td>
            <td class="px-6 py-4 text-slate-600">${BI.escapar(p.categoria?.nombre || '—')}</td>
            <td class="px-6 py-4 text-slate-800">${BI.numero(p.stock)} <span class="text-xs text-slate-400">/ mín. ${p.stock_minimo}</span></td>
            <td class="px-6 py-4 text-slate-800">${BI.moneda(p.precio)}${detalleCosto(p)}</td>
            <td class="px-6 py-4">${estadoStock(p)}</td>
            <td class="px-6 py-4 text-right whitespace-nowrap">
                <button data-al-pulsar="ajustarStock" data-argumento="${p.id}" title="Mover stock" aria-label="Mover stock"
                    class="p-1.5 text-slate-400 hover:text-indigo-600 hover:bg-indigo-50 rounded-lg transition">
                    <i data-lucide="package-plus" class="w-4 h-4"></i>
                </button>
                <button data-al-pulsar="verHistorial" data-argumento="${p.id}" title="Historial de stock" aria-label="Historial de stock"
                    class="p-1.5 text-slate-400 hover:text-indigo-600 hover:bg-indigo-50 rounded-lg transition">
                    <i data-lucide="history" class="w-4 h-4"></i>
                </button>
                ${BI.botonSoloAdmin({
                    icono: 'pencil',
                    titulo: 'Editar producto',
                    accion: 'editarProducto', argumento: p.id,
                    colorHover: 'indigo',
                })}
                ${BI.botonSoloAdmin({
                    icono: 'trash-2',
                    titulo: 'Eliminar producto',
                    accion: 'eliminarProducto', argumento: p.id,
                })}
            </td>
        </tr>`).join('') + BI.filaLimite(COLUMNAS, productosMostrados.length, LIMITE);
    BI.refrescarIconos();
}

async function recargar() {
    await Promise.all([cargarProductos(), cargarResumen()]);
}

// ------------------------------------------------------ Movimientos de stock

const modalStock = BI.crearModal('modalStock', 'formStock');
const cerrarModalStock = () => modalStock.cerrar();
BI.registrarAcciones({ cerrarModalStock });
const stockTipo = document.getElementById('stockTipo');
const stockCantidad = document.getElementById('stockCantidad');
const stockPrevio = document.getElementById('stockPrevio');
let productoActivo = null;

function ajustarStock(id) {
    productoActivo = productosMostrados.find((p) => p.id === id);
    document.getElementById('stockProducto').textContent = `${productoActivo.nombre} (${productoActivo.sku})`;
    document.getElementById('formStock').reset();
    mostrarStockPrevio();
    modalStock.abrir();
    setTimeout(() => stockCantidad.focus(), 50);
}

function mostrarStockPrevio() {
    const { stock } = productoActivo;
    if (stockCantidad.value === '') {
        stockPrevio.textContent = `Stock actual: ${BI.numero(stock)}`;
        return;
    }
    const cantidad = Number(stockCantidad.value);
    const final = { entrada: stock + cantidad, salida: stock - cantidad, conteo: cantidad }[stockTipo.value];
    stockPrevio.textContent = final < 0
        ? `No puedes retirar ${BI.numero(cantidad)}: solo hay ${BI.numero(stock)}.`
        : `Stock actual: ${BI.numero(stock)} → quedará en ${BI.numero(final)}`;
}

async function guardarStock() {
    if (!document.getElementById('formStock').reportValidity()) return;
    const datos = {
        tipo: stockTipo.value,
        cantidad: Number(stockCantidad.value),
        motivo: document.getElementById('stockMotivo').value.trim(),
    };
    try {
        await BI.conBotonOcupado(document.getElementById('btnGuardarStock'),
            () => BI.api(`/productos/${productoActivo.id}/movimientos`, { metodo: 'POST', datos }));
        cerrarModalStock();
        await recargar();
    } catch (error) {
        BI.avisar(`No se pudo mover el stock.\n\n${error.message}`);
    }
}

stockTipo.addEventListener('change', mostrarStockPrevio);
stockCantidad.addEventListener('input', mostrarStockPrevio);

const modalHistorial = BI.crearModal('modalHistorial');
const cerrarModalHistorial = () => modalHistorial.cerrar();
BI.registrarAcciones({ cerrarModalHistorial });
const TIPOS_MOVIMIENTO = {
    inicial: 'Stock inicial', venta: 'Venta', anulacion: 'Anulación', devolucion: 'Devolución', compra: 'Compra',
    entrada: 'Entrada', salida: 'Salida', conteo: 'Conteo',
};

async function verHistorial(id) {
    const producto = productosMostrados.find((p) => p.id === id);
    const tabla = document.getElementById('tablaHistorial');
    productoActivo = producto;
    document.getElementById('historialProducto').textContent = `${producto.nombre} (${producto.sku}) · últimos 100 movimientos`;
    BI.filaEstado(tabla, 5, 'cargando');
    modalHistorial.abrir();

    let movimientos;
    try {
        movimientos = await BI.api(`/productos/${id}/movimientos`);
    } catch (error) {
        const { titulo, detalle } = BI.mensajeCarga(error);
        if (productoActivo === producto) BI.filaEstado(tabla, 5, 'error', titulo, detalle);
        return;
    }
    if (productoActivo !== producto) return; // Se abrió otro producto mientras cargaba.
    if (!movimientos.length) {
        BI.filaEstado(tabla, 5, 'vacio', 'Aún no hay movimientos');
        return;
    }
    tabla.innerHTML = movimientos.map((m) => `
        <tr>
            <td class="px-4 py-3 text-slate-600 whitespace-nowrap">${BI.fecha(m.fecha)}</td>
            <td class="px-4 py-3">
                <p class="font-medium text-slate-800">${TIPOS_MOVIMIENTO[m.tipo] || BI.escapar(m.tipo)}</p>
                <p class="text-xs text-slate-500">${BI.escapar(m.motivo || '')}</p>
            </td>
            <td class="px-4 py-3 text-right font-medium ${m.cantidad > 0 ? 'text-emerald-700' : 'text-rose-600'}">${m.cantidad > 0 ? '+' : ''}${BI.numero(m.cantidad)}</td>
            <td class="px-4 py-3 text-right text-slate-800">${BI.numero(m.stock_resultante)}</td>
            <td class="px-4 py-3 text-slate-600">${BI.escapar(m.usuario || 'Sistema')}</td>
        </tr>`).join('');
}

// ---------------------------------------------------- Edición del producto

const modalEditar = BI.crearModal('modalEditar', 'formEditar');
const cerrarModalEditar = () => modalEditar.cerrar();
BI.registrarAcciones({ cerrarModalEditar });
const editarNombre = document.getElementById('editarNombre');
const editarSku = document.getElementById('editarSku');
const editarCategoria = document.getElementById('editarCategoria');
const editarDescripcion = document.getElementById('editarDescripcion');
const editarPrecio = document.getElementById('editarPrecio');
const editarCosto = document.getElementById('editarCosto');
const editarMinimo = document.getElementById('editarMinimo');

function editarProducto(id) {
    productoActivo = productosMostrados.find((p) => p.id === id);
    document.getElementById('editarActual').textContent = `${productoActivo.nombre} (${productoActivo.sku})`;
    editarNombre.value = productoActivo.nombre;
    editarSku.value = productoActivo.sku;
    editarCategoria.value = productoActivo.categoria?.id || '';
    editarDescripcion.value = productoActivo.descripcion || '';
    editarPrecio.value = productoActivo.precio.toFixed(2);
    editarCosto.value = productoActivo.costo === null ? '' : productoActivo.costo.toFixed(2);
    editarMinimo.value = productoActivo.stock_minimo;
    mostrarGanancia();
    modalEditar.abrir();
}

function mostrarGanancia() {
    const precio = Number(editarPrecio.value);
    document.getElementById('editarGanancia').textContent = editarCosto.value === '' || !precio
        ? 'Registra el costo para conocer la ganancia.'
        : `Ganancia: ${textoMargen(precio, Number(editarCosto.value))}`;
}

async function guardarEdicion() {
    if (!document.getElementById('formEditar').reportValidity()) return;
    const datos = {
        nombre: editarNombre.value.trim(),
        categoria_id: editarCategoria.value || null,
        descripcion: editarDescripcion.value.trim() || null,
        precio: editarPrecio.value,
        costo: editarCosto.value === '' ? null : editarCosto.value,
        stock_minimo: Number(editarMinimo.value),
    };
    try {
        await BI.conBotonOcupado(document.getElementById('btnGuardarEdicion'),
            () => BI.api(`/productos/${productoActivo.id}`, { metodo: 'PATCH', datos }));
        cerrarModalEditar();
        await recargar();
    } catch (error) {
        BI.avisar(`No se pudo guardar el cambio.\n\n${error.message}`);
    }
}

editarPrecio.addEventListener('input', mostrarGanancia);
editarCosto.addEventListener('input', mostrarGanancia);
document.getElementById('campoCosto').classList.toggle('hidden', !BI.esAdmin());

async function eliminarProducto(id) {
    const producto = productosMostrados.find((p) => p.id === id);
    if (!await BI.confirmar(`¿Eliminar el producto «${producto.nombre}» (${producto.sku})?`)) return;
    try {
        await BI.api(`/productos/${id}`, { metodo: 'DELETE' });
        await recargar();
    } catch (error) {
        BI.avisar(error.message);
    }
}

async function exportarInventario() {
    let filas;
    try {
        filas = await BI.apiTodo('/productos', filtrosActuales());
    } catch (error) {
        BI.avisar(`No se pudo exportar.\n\n${error.message}`);
        return;
    }
    if (!filas.length) {
        BI.avisar('No hay productos para exportar.');
        return;
    }
    BI.descargarCsv(`inventario_${BI.hoy()}.csv`, [
        { titulo: 'SKU', valor: (p) => p.sku },
        { titulo: 'Producto', valor: (p) => p.nombre },
        { titulo: 'Categoría', valor: (p) => p.categoria?.nombre || '' },
        { titulo: 'Stock', valor: (p) => p.stock },
        { titulo: 'Stock mínimo', valor: (p) => p.stock_minimo },
        { titulo: 'Precio (S/)', valor: (p) => p.precio.toFixed(2) },
        ...(BI.esAdmin() ? [{ titulo: 'Costo (S/)', valor: (p) => p.costo?.toFixed(2) ?? '' }] : []),
        { titulo: 'Valor en stock (S/)', valor: (p) => (p.precio * p.stock).toFixed(2) },
    ], filas);
}

// ------------------------------------------------------------ Nuevo producto

const modal = BI.crearModal('modalProducto', 'formProducto');
const formProducto = document.getElementById('formProducto');
const prodNombre = document.getElementById('prodNombre');
const prodSku = document.getElementById('prodSku');
const prodPrecio = document.getElementById('prodPrecio');
const prodCosto = document.getElementById('prodCosto');

function pasoProducto(paso) {
    BI.mostrarPaso('modalProducto', paso, paso === 1 ? 'Datos del producto' : 'Precio y stock');
    BI.enfocarConTeclado(paso === 1 ? prodNombre : prodPrecio);
}

function abrirModalProducto() {
    modal.abrir();
    pasoProducto(1);
    pintarPrevia();
}

// El navegador señala el primer dato que falte en el paso 1.
function continuarProducto() {
    if ([prodNombre, prodSku].every((campo) => campo.reportValidity())) pasoProducto(2);
}

function pintarPrevia() {
    const poner = (id, texto) => { document.getElementById(id).textContent = texto; };
    const precio = Number(prodPrecio.value);
    const existencias = document.getElementById('prodStock').value;
    poner('previaNombre', prodNombre.value.trim() || 'Nombre del producto');
    poner('previaSku', `${prodSku.value.trim().toUpperCase() || 'CÓDIGO'}${existencias === '' ? '' : ` · Quedan ${BI.numero(existencias)}`}`);
    poner('previaPrecio', BI.moneda(precio));
    poner('previaGanancia', !BI.esAdmin() || !precio || prodCosto.value === ''
        ? '' : `Ganancia: ${textoMargen(precio, Number(prodCosto.value))}`);
}

formProducto.addEventListener('input', pintarPrevia);
const cerrarModalProducto = () => modal.cerrar();
BI.registrarAcciones({ cerrarModalProducto, volverADatosProducto: () => pasoProducto(1) });

async function guardarProducto() {
    if (!formProducto.reportValidity()) return;

    const valor = (id) => document.getElementById(id).value.trim();
    const datos = {
        sku: valor('prodSku'),
        nombre: valor('prodNombre'),
        descripcion: valor('prodDescripcion') || null,
        precio: valor('prodPrecio'),
        costo: valor('prodCosto') || null,
        stock: Number(valor('prodStock')),
        stock_minimo: Number(valor('prodStockMinimo')),
        categoria_id: valor('prodCategoria') || null,
    };
    try {
        await BI.conBotonOcupado(document.getElementById('btnGuardarProducto'),
            () => BI.api('/productos', { metodo: 'POST', datos }));
        cerrarModalProducto();
        BI.avisar(`Producto agregado: ${datos.nombre}`, 'exito');
        await recargar();
    } catch (error) {
        BI.avisar(`No se pudo guardar el producto.\n\n${error.message}`);
        if (error.message.includes('SKU')) { // Código repetido: se corrige en el paso 1.
            pasoProducto(1);
            prodSku.select();
        }
    }
}

// ----------------------------------------------------------- Nueva categoría

const modalCategoria = BI.crearModal('modalCategoria', 'formCategoria');

const campoCategoria = document.getElementById('catNombre');
const errorCategoria = document.getElementById('catError');

// Los errores se muestran dentro de la ventana, debajo del campo, en vez de
// en una alerta del navegador.
function mostrarErrorCategoria(texto) {
    errorCategoria.textContent = texto;
    errorCategoria.classList.remove('hidden');
    campoCategoria.classList.add('border-rose-400', 'focus:ring-rose-500', 'focus:border-rose-500');
    campoCategoria.focus();
}

function ocultarErrorCategoria() {
    errorCategoria.classList.add('hidden');
    campoCategoria.classList.remove('border-rose-400', 'focus:ring-rose-500', 'focus:border-rose-500');
}

const pasoFormulario = document.getElementById('formCategoria');
const pasoConfirmar = document.getElementById('confirmarCategoria');
let categoriaPendiente = null;

// La ventana tiene dos pasos: escribir el nombre y confirmar.
function mostrarPaso(paso) {
    pasoFormulario.classList.toggle('hidden', paso !== 'formulario');
    pasoConfirmar.classList.toggle('hidden', paso !== 'confirmar');
}

function abrirModalCategoria() {
    categoriaPendiente = null;
    mostrarPaso('formulario');
    ocultarErrorCategoria();
    pintarListaCategorias();
    modalCategoria.abrir();
    setTimeout(() => campoCategoria.focus(), 50);
}
const cerrarModalCategoria = () => modalCategoria.cerrar();
BI.registrarAcciones({ cerrarModalCategoria });

campoCategoria.addEventListener('input', ocultarErrorCategoria);

async function guardarCategoria() {
    // Mismo criterio que el servidor: sin espacios sobrantes.
    const nombre = campoCategoria.value.trim().replace(/\s+/g, ' ');
    campoCategoria.value = nombre;
    if (!nombre) {
        mostrarErrorCategoria('Escribe el nombre de la categoría.');
        return;
    }
    if (categorias.some((c) => c.nombre.toLowerCase() === nombre.toLowerCase())) {
        mostrarErrorCategoria(`Ya existe una categoría llamada «${nombre}».`);
        return;
    }

    // Validado: se pide confirmación antes de crearla.
    categoriaPendiente = nombre;
    document.getElementById('confirmarCategoriaNombre').textContent = `«${nombre}»`;
    mostrarPaso('confirmar');
}

// «Cancelar» en la confirmación vuelve al formulario con el nombre escrito.
function volverACategoria() {
    categoriaPendiente = null;
    mostrarPaso('formulario');
    campoCategoria.focus();
}

async function confirmarCategoria() {
    if (!categoriaPendiente) return;
    const nombre = categoriaPendiente;
    try {
        const nueva = await BI.conBotonOcupado(document.getElementById('btnConfirmarCategoria'),
            () => BI.api('/categorias', { metodo: 'POST', datos: { nombre } }));
        cerrarModalCategoria();
        await cargarCategorias();
        // Deja la nueva categoría preseleccionada para el siguiente producto.
        selectCategoriaModal.value = nueva.id;
    } catch (error) {
        // Vuelve al formulario y muestra el motivo debajo del campo.
        volverACategoria();
        mostrarErrorCategoria(error.message);
    }
}

buscarProducto.addEventListener('input', BI.demorar(cargarProductos));
filtroCategoria.addEventListener('change', cargarProductos);
document.getElementById('btnExportar').addEventListener('click', exportarInventario);

cargarCategorias();
recargar();
