// scripts/ticket.js
// Detalle de una venta: ticket para imprimir o enviar, cobro de lo pendiente,
// devolución de productos y anulación. Lo usa la página de Ventas.

const modalTicket = BI.crearModal('modalTicket');
BI.registrarAcciones({ cerrarTicket: () => modalTicket.cerrar() });
const marcoTicket = document.getElementById('marcoTicket');
const accionesTicket = document.getElementById('accionesTicket');

let ventaAbierta = null;
let negocio = null;

const OPCIONES_COBRO = Object.entries(BI.METODOS_PAGO).filter(([clave]) => clave !== 'credito');
const AVISO_CAJA = 'El efectivo se anota en tu caja si la tienes abierta.';

async function verVenta(venta) {
    try {
        negocio ??= await BI.api('/negocio');
    } catch (error) {
        BI.avisar(BI.mensajeCarga(error).titulo);
        return;
    }
    ventaAbierta = venta;
    marcoTicket.srcdoc = ticketHtml(venta);
    pintarAcciones();
    modalTicket.abrir();
}

const cantidadFinal = (linea) => linea.cantidad - linea.cantidad_devuelta;

function ticketHtml(v) {
    const e = BI.escapar;
    const fila = (texto, monto, clase = '') => `<tr class="${clase}"><td>${texto}</td><td class="n">${monto}</td></tr>`;
    return `<!DOCTYPE html><html lang="es"><head><meta charset="UTF-8"><title>${e(v.codigo)}</title><style>
        @page { size: 80mm auto; margin: 4mm; }
        body { font: 12px/1.4 Arial, sans-serif; color: #000; width: 72mm; margin: 8px auto; }
        h1 { font-size: 15px; margin: 0; } .c { text-align: center; } p { margin: 2px 0; }
        table { width: 100%; border-collapse: collapse; } td { padding: 2px 0; vertical-align: top; }
        .n { text-align: right; white-space: nowrap; padding-left: 8px; }
        hr { border: 0; border-top: 1px dashed #000; margin: 6px 0; } .t td { font-size: 15px; font-weight: bold; }
        .a { border: 2px solid #000; font-weight: bold; padding: 4px; }
    </style></head><body>
        <div class="c">
            <h1>${e(negocio.nombre)}</h1>
            ${negocio.ruc ? `<p>RUC ${e(negocio.ruc)}</p>` : ''}
            ${negocio.direccion ? `<p>${e(negocio.direccion)}</p>` : ''}
            ${negocio.telefono ? `<p>Tel. ${e(negocio.telefono)}</p>` : ''}
        </div><hr>
        ${v.estado === 'anulado' ? '<p class="c a">VENTA ANULADA</p>' : ''}
        <p>Nota de venta ${e(v.codigo)}</p>
        <p>${e(BI.fecha(v.fecha))}</p>
        <p>Cliente: ${e(v.cliente || 'Público general')}</p>
        ${v.cliente_dni ? `<p>DNI: ${e(v.cliente_dni)}</p>` : ''}
        <p>Atendió: ${e(v.vendedor)}</p><hr>
        <table>${v.lineas.map((l) => fila(
            `${e(l.producto)}<br>${l.cantidad} x ${BI.moneda(l.precio_unitario)}${l.cantidad_devuelta ? `<br>Devueltos: ${l.cantidad_devuelta}` : ''}`,
            BI.moneda(l.subtotal))).join('')}</table><hr>
        <table>
            ${v.descuento || v.devuelto ? fila('Subtotal', BI.moneda(v.subtotal)) : ''}
            ${v.descuento ? fila('Descuento', `- ${BI.moneda(v.descuento)}`) : ''}
            ${v.devuelto ? fila('Devolución', `- ${BI.moneda(v.devuelto)}`) : ''}
            ${fila('TOTAL', BI.moneda(v.total), 't')}
            ${v.pagos.map((p) => fila(`${p.monto < 0 ? 'Reembolso' : 'Pago'} ${e(BI.metodoPago(p.metodo_pago))}<br>${e(BI.fecha(p.fecha, false))}`, BI.moneda(p.monto))).join('')}
            ${v.saldo ? fila('POR PAGAR', BI.moneda(v.saldo), 't') : ''}
        </table><hr>
        ${negocio.mensaje_ticket ? `<p class="c">${e(negocio.mensaje_ticket)}</p>` : ''}
        <p class="c">No es boleta ni factura electrónica.</p>
    </body></html>`;
}

function pintarAcciones() {
    const v = ventaAbierta;
    const boton = (icono, texto, accion, clase = 'border border-slate-200 text-slate-700 hover:bg-slate-50') => `
        <button type="button" ${BI.atributosAccion(accion)} class="flex items-center justify-center gap-2 px-3 py-2 rounded-lg text-sm font-medium transition ${clase}">
            <i data-lucide="${icono}" class="w-4 h-4"></i>${texto}</button>`;
    const unidades = v.lineas.reduce((s, l) => s + cantidadFinal(l), 0);
    const anulada = v.estado === 'anulado';
    accionesTicket.innerHTML = [
        v.saldo ? boton('hand-coins', `Cobrar ${BI.moneda(v.saldo)}`, 'cobrarVenta', 'col-span-2 bg-indigo-600 hover:bg-indigo-700 text-white') : '',
        boton('printer', 'Imprimir', 'imprimirTicket'),
        boton('message-circle', 'WhatsApp', 'enviarTicket'),
        BI.esAdmin() && !anulada && unidades > 1 ? boton('undo-2', 'Devolver', 'devolverProductos') : '',
        BI.esAdmin() && !anulada ? boton('ban', 'Anular venta', 'anularVenta', 'border border-rose-200 text-rose-600 hover:bg-rose-50') : '',
    ].join('');
    BI.refrescarIconos();
}

function imprimirTicket() {
    marcoTicket.contentWindow.focus();
    marcoTicket.contentWindow.print();
}

function enviarTicket() {
    const v = ventaAbierta;
    const texto = [
        `*${negocio.nombre}*`,
        `Nota de venta ${v.codigo} - ${BI.fecha(v.fecha)}`,
        '',
        ...v.lineas.map((l) => `${l.cantidad} x ${l.producto}: ${BI.moneda(l.subtotal)}`),
        '',
        ...(v.descuento ? [`Descuento: -${BI.moneda(v.descuento)}`] : []),
        ...(v.devuelto ? [`Devolución: -${BI.moneda(v.devuelto)}`] : []),
        `*Total: ${BI.moneda(v.total)}*`,
        ...(v.saldo ? [`Por pagar: ${BI.moneda(v.saldo)}`] : []),
        ...(negocio.mensaje_ticket ? ['', negocio.mensaje_ticket] : []),
    ].join('\n');
    window.open(BI.enlaceWhatsapp(v.cliente_telefono, texto), '_blank', 'noopener');
}

// Tras cada operación se muestra la venta actualizada y se refresca la lista.
async function ventaCambiada(venta) {
    await Promise.all([verVenta(venta), cargarVentas(), cargarResumen()]);
}

const operar = (accion, datos) => BI.api(`/ventas/${ventaAbierta.id}/${accion}`, { metodo: 'POST', datos });

const campoReembolso = () => ({
    nombre: 'metodo_pago', etiqueta: '¿Cómo devuelves el dinero?', opciones: OPCIONES_COBRO, ayuda: AVISO_CAJA,
    valor: ventaAbierta.metodo_pago === 'credito' ? 'efectivo' : ventaAbierta.metodo_pago,
});

function cobrarVenta() {
    BI.formulario({
        titulo: `Cobrar ${ventaAbierta.codigo}`,
        texto: `Falta pagar ${BI.moneda(ventaAbierta.saldo)}. Puedes cobrar todo o una parte.`,
        campos: [
            { nombre: 'monto', etiqueta: 'Monto recibido (S/)', tipo: 'number', valor: ventaAbierta.saldo.toFixed(2), requerido: true, atributos: `min="0.01" step="0.01" max="${ventaAbierta.saldo}"` },
            { nombre: 'metodo_pago', etiqueta: 'Forma de pago', opciones: OPCIONES_COBRO, ayuda: AVISO_CAJA },
        ],
        boton: 'Registrar cobro',
        enviar: (datos) => operar('pagos', datos),
        despues: ventaCambiada,
    });
}

function devolverProductos() {
    const lineas = ventaAbierta.lineas.filter(cantidadFinal);
    BI.formulario({
        titulo: 'Devolver productos',
        texto: 'Indica cuántas unidades regresan. Vuelven al inventario y se descuentan de la venta.',
        campos: [
            ...lineas.map((l) => ({
                nombre: l.id, etiqueta: `${l.producto} (quedan ${cantidadFinal(l)})`, tipo: 'number', valor: 0, requerido: true,
                atributos: `min="0" step="1" max="${cantidadFinal(l)}"`,
            })),
            campoReembolso(),
        ],
        boton: 'Registrar devolución',
        enviar: ({ metodo_pago, ...cantidades }) => {
            const devueltas = Object.entries(cantidades).filter(([, n]) => Number(n) > 0)
                .map(([detalle_id, n]) => ({ detalle_id, cantidad: Number(n) }));
            if (!devueltas.length) throw new Error('Indica al menos una unidad.');
            return operar('devoluciones', { metodo_pago, lineas: devueltas });
        },
        despues: ventaCambiada,
    });
}

function anularVenta() {
    const pagado = ventaAbierta.pagado;
    BI.formulario({
        titulo: `¿Anular la venta ${ventaAbierta.codigo}?`,
        texto: `Los productos vuelven al inventario y la venta deja de contar en los reportes.${pagado ? ` Se devuelven ${BI.moneda(pagado)} al cliente.` : ''}`,
        campos: pagado ? [campoReembolso()] : [],
        boton: 'Anular venta',
        peligro: true,
        enviar: (datos) => operar('anular', datos),
        despues: ventaCambiada,
    });
}
