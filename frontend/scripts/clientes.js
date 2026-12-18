// scripts/clientes.js
// Gestión de clientes: KPIs, listado con historial de compras, alta, edición y baja.

lucide.createIcons();

const tablaClientes = document.getElementById('tablaClientes');
const buscarCliente = document.getElementById('buscarCliente');
const COLUMNAS = 5;
const LIMITE = 500;

let clientesMostrados = [];

async function cargarResumen() {
    try {
        const r = await BI.api('/clientes/resumen');
        BI.ponerKpi('kpiTotal', BI.numero(r.total_clientes));
        BI.ponerKpi('kpiNuevos', BI.numero(r.nuevos_mes));
        BI.ponerKpi('kpiFrecuentes', BI.numero(r.clientes_frecuentes));
        BI.ponerKpi('kpiTicket', BI.moneda(r.ticket_promedio));
    } catch {
        // La tabla ya muestra el mensaje de error de conexión.
    }
}

function iniciales(nombre) {
    return nombre.split(/\s+/).filter(Boolean).slice(0, 2).map((p) => p[0].toUpperCase()).join('');
}

function filtrosActuales() {
    const texto = buscarCliente.value.trim();
    return texto ? { buscar: texto } : {};
}

async function cargarClientes() {
    const filtros = filtrosActuales();
    const texto = filtros.buscar;

    BI.filaEstado(tablaClientes, COLUMNAS, 'cargando');
    try {
        clientesMostrados = await BI.api(`/clientes?${new URLSearchParams({ ...filtros, limite: LIMITE })}`);
    } catch (error) {
        const { titulo, detalle } = BI.mensajeCarga(error);
        BI.filaEstado(tablaClientes, COLUMNAS, 'error', titulo, detalle);
        return;
    }

    if (!clientesMostrados.length) {
        BI.filaEstado(tablaClientes, COLUMNAS, 'vacio',
            texto ? 'Ningún cliente coincide con la búsqueda' : 'Aún no hay clientes registrados',
            texto ? 'Prueba con otro nombre, correo o teléfono.' : 'Pulsa «Agregar Cliente» para registrar el primero.');
        return;
    }

    tablaClientes.innerHTML = clientesMostrados.map((c) => `
        <tr class="hover:bg-slate-50">
            <td class="px-6 py-4">
                <div class="flex items-center gap-3">
                    <div class="w-9 h-9 rounded-full bg-indigo-50 text-indigo-600 flex items-center justify-center text-xs font-bold">${BI.escapar(iniciales(c.nombre))}</div>
                    <div>
                        <p class="font-medium text-slate-800">${BI.escapar(c.nombre)}</p>
                        <p class="text-xs text-slate-400">Cliente desde ${BI.fecha(c.created_at, false)}</p>
                    </div>
                </div>
            </td>
            <td class="px-6 py-4">
                <p class="text-slate-600">${BI.escapar(c.email || '—')}</p>
                <p class="text-xs text-slate-400">${BI.escapar(c.telefono || '')}</p>
            </td>
            <td class="px-6 py-4 text-slate-600">${c.ultima_compra ? BI.fecha(c.ultima_compra) : 'Sin compras'}</td>
            <td class="px-6 py-4">
                <p class="font-medium text-slate-800">${BI.moneda(c.total_gastado)}</p>
                <p class="text-xs text-slate-400">${c.compras} ${c.compras === 1 ? 'compra' : 'compras'}</p>
                ${c.deuda ? `<p class="text-xs font-medium text-amber-700">Debe ${BI.moneda(c.deuda)}</p>` : ''}
            </td>
            <td class="px-6 py-4 text-right whitespace-nowrap">
                <button data-al-pulsar="editarCliente" data-argumento="${c.id}" title="Editar cliente" aria-label="Editar cliente"
                    class="p-1.5 text-slate-400 hover:text-indigo-600 hover:bg-indigo-50 rounded-lg transition">
                    <i data-lucide="pencil" class="w-4 h-4"></i>
                </button>
                ${BI.botonSoloAdmin({
                    icono: 'trash-2',
                    titulo: 'Eliminar cliente',
                    accion: 'eliminarCliente', argumento: c.id,
                })}
            </td>
        </tr>`).join('') + BI.filaLimite(COLUMNAS, clientesMostrados.length, LIMITE);
    BI.refrescarIconos();
}

async function recargar() {
    await Promise.all([cargarClientes(), cargarResumen()]);
}

async function eliminarCliente(id) {
    const cliente = clientesMostrados.find((c) => c.id === id);
    if (!await BI.confirmar(`¿Eliminar al cliente «${cliente.nombre}»?`)) return;
    try {
        await BI.api(`/clientes/${id}`, { metodo: 'DELETE' });
        await recargar();
    } catch (error) {
        BI.avisar(error.message);
    }
}

async function exportarClientes() {
    let filas;
    try {
        filas = await BI.apiTodo('/clientes', filtrosActuales());
    } catch (error) {
        BI.avisar(`No se pudo exportar.\n\n${error.message}`);
        return;
    }
    if (!filas.length) {
        BI.avisar('No hay clientes para exportar.');
        return;
    }
    BI.descargarCsv(`clientes_${BI.hoy()}.csv`, [
        { titulo: 'Nombre', valor: (c) => c.nombre },
        { titulo: 'Email', valor: (c) => c.email || '' },
        { titulo: 'Teléfono', valor: (c) => c.telefono || '' },
        { titulo: 'Compras', valor: (c) => c.compras },
        { titulo: 'Última compra', valor: (c) => (c.ultima_compra ? BI.fecha(c.ultima_compra) : '') },
        { titulo: 'Total gastado (S/)', valor: (c) => c.total_gastado.toFixed(2) },
        { titulo: 'Debe (S/)', valor: (c) => c.deuda.toFixed(2) },
    ], filas);
}

// ---------------------------------------------------- Nuevo cliente y edición

const modal = BI.crearModal('modalCliente', 'formCliente');
let clienteEnEdicion = null; // null = se está creando uno nuevo

function abrirFormulario(cliente) {
    clienteEnEdicion = cliente;
    document.getElementById('tituloCliente').textContent = cliente ? 'Editar Cliente' : 'Registrar Nuevo Cliente';
    document.getElementById('cliNombre').value = cliente?.nombre || '';
    document.getElementById('cliEmail').value = cliente?.email || '';
    document.getElementById('cliTelefono').value = cliente?.telefono || '';
    modal.abrir();
}

const abrirModalCliente = () => abrirFormulario(null);
const editarCliente = (id) => abrirFormulario(clientesMostrados.find((c) => c.id === id));
const cerrarModalCliente = () => modal.cerrar();
BI.registrarAcciones({ abrirModalCliente, editarCliente, cerrarModalCliente });

async function guardarCliente() {
    const formulario = document.getElementById('formCliente');
    if (!formulario.reportValidity()) return;

    const valor = (id) => document.getElementById(id).value.trim();
    const datos = {
        nombre: valor('cliNombre'),
        email: valor('cliEmail') || null,
        telefono: valor('cliTelefono') || null,
    };
    try {
        await BI.conBotonOcupado(document.getElementById('btnGuardarCliente'),
            () => (clienteEnEdicion
                ? BI.api(`/clientes/${clienteEnEdicion.id}`, { metodo: 'PUT', datos })
                : BI.api('/clientes', { metodo: 'POST', datos })));
        cerrarModalCliente();
        await recargar();
    } catch (error) {
        BI.avisar(`No se pudo guardar el cliente.\n\n${error.message}`);
    }
}

buscarCliente.addEventListener('input', BI.demorar(cargarClientes));
document.getElementById('btnExportar').addEventListener('click', exportarClientes);

recargar();
