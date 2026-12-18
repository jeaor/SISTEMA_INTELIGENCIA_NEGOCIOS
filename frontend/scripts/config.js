// scripts/config.js
// Cambio de contraseña, datos del negocio, código QR de Yape / Plin y (solo administradores)
// gestión de usuarios y permisos.

lucide.createIcons();

document.getElementById('formPassword').addEventListener('submit', async function (evento) {
    evento.preventDefault();

    const actual = document.getElementById('currentPassword').value;
    const nueva = document.getElementById('newPassword').value;
    const confirmacion = document.getElementById('confirmPassword').value;

    if (nueva !== confirmacion) {
        BI.avisar('La nueva contraseña y la confirmación no coinciden.');
        return;
    }
    if (nueva.length < 8) {
        BI.avisar('La nueva contraseña debe tener al menos 8 caracteres.');
        return;
    }

    const boton = this.querySelector('button[type="submit"]');
    try {
        const sesion = await BI.conBotonOcupado(boton, () => BI.api('/autenticacion/contrasena', {
            metodo: 'PUT',
            datos: { contrasena_actual: actual, contrasena_nueva: nueva },
        }));
        // El cambio invalida todas las sesiones; esta continúa con un token nuevo.
        BI.guardarSesion(sesion.token, sesion.usuario);
        BI.avisar('Contraseña actualizada correctamente.\n\nSe cerró la sesión en los demás dispositivos.', 'exito');
        this.reset();
    } catch (error) {
        BI.avisar(`No se pudo actualizar la contraseña.\n\n${error.message}`);
    }
});

// Abre WhatsApp con el teléfono que se muestra en la tarjeta de soporte.
function contactar() {
    const telefono = document.getElementById('telefonoSoporte').textContent;
    if (telefono.replace(/\D/g, '').endsWith('999999999')) {
        BI.avisar('El teléfono de soporte todavía es de ejemplo. Falta poner el número real.');
        return;
    }
    window.open(BI.enlaceWhatsapp(telefono, 'Hola, necesito ayuda con Business BI.'), '_blank', 'noopener');
}

// ------------------------------------------------------- Datos del negocio
// Salen en el ticket. Todos los ven; solo el administrador los cambia.

const formNegocio = document.getElementById('formNegocio');

async function cargarNegocio() {
    const aviso = document.getElementById('negocioAviso');
    try {
        const datos = await BI.api('/negocio');
        for (const campo of formNegocio.querySelectorAll('input')) {
            campo.value = datos[campo.name] ?? '';
            campo.disabled = !BI.esAdmin();
        }
        formNegocio.querySelector('button').hidden = !BI.esAdmin();
        aviso.textContent = BI.esAdmin() ? '' : 'Solo el administrador puede cambiar estos datos.';
    } catch (error) {
        aviso.textContent = BI.mensajeCarga(error).titulo;
    }
}

formNegocio.addEventListener('submit', async (evento) => {
    evento.preventDefault();
    try {
        await BI.conBotonOcupado(formNegocio.querySelector('button'), () => BI.api('/negocio', {
            metodo: 'PATCH', datos: Object.fromEntries(new FormData(formNegocio)),
        }));
        BI.avisar('Datos del negocio guardados.', 'exito');
    } catch (error) {
        BI.avisar(`No se pudieron guardar los datos.\n\n${error.message}`);
    }
});

cargarNegocio();

// ------------------------------------------------- Código QR de Yape / Plin
// Todos lo ven; solo el administrador lo puede cambiar (el servidor también
// lo exige, así que desactivar los controles es solo para mayor claridad).

const formQr = document.getElementById('formQr');
const qrArchivo = document.getElementById('qrArchivo');
const qrTitular = document.getElementById('qrTitular');
const qrVistaPrevia = document.getElementById('qrVistaPrevia');
const qrEstado = document.getElementById('qrEstado');
const btnQuitarQr = document.getElementById('btnQuitarQr');
const TIPOS_QR = ['image/png', 'image/jpeg', 'image/webp'];
const TAMANO_MAXIMO_QR = 2 * 1024 * 1024;

let qrGuardado = null;   // Lo que hay en la base de datos.
let qrPendiente = null;  // Imagen elegida y aún no guardada (data URL).

function pintarVistaPrevia(imagen, nota) {
    if (!imagen) {
        qrVistaPrevia.className = 'w-52 h-52 mx-auto rounded-xl border border-dashed border-slate-200 bg-slate-50 flex flex-col items-center justify-center text-center text-slate-400 p-2';
        qrVistaPrevia.innerHTML = `<i data-lucide="qr-code" class="w-8 h-8 mb-2"></i><p class="text-xs">${BI.escapar(nota || 'Sin código QR')}</p>`;
    } else {
        qrVistaPrevia.className = 'w-52 mx-auto text-center';
        qrVistaPrevia.innerHTML = `
            <img src="${imagen}" alt="Código QR de Yape / Plin" class="w-52 h-52 object-contain bg-white rounded-xl border border-slate-200 p-2">
            ${nota ? `<p class="text-xs text-amber-600 mt-2">${BI.escapar(nota)}</p>` : ''}`;
    }
    BI.refrescarIconos();
}

function pintarEstadoQr() {
    const configurado = qrGuardado?.configurado;
    qrEstado.textContent = configurado ? 'Configurado' : 'Sin configurar';
    qrEstado.className = `px-2 py-1 rounded-full text-xs font-medium ${configurado ? 'bg-emerald-50 text-emerald-700' : 'bg-amber-50 text-amber-700'}`;
    if (configurado && qrGuardado.actualizado_en) qrEstado.title = `Actualizado el ${BI.fecha(qrGuardado.actualizado_en)}`;
    btnQuitarQr.classList.toggle('hidden', !configurado || !BI.esAdmin());
}

async function cargarQr() {
    try {
        qrGuardado = await BI.api('/pagos/qr-yape-plin');
    } catch (error) {
        pintarVistaPrevia(null, BI.mensajeCarga(error).titulo);
        return;
    }
    qrPendiente = null;
    qrArchivo.value = '';
    qrTitular.value = qrGuardado.titular || '';
    pintarVistaPrevia(qrGuardado.configurado ? qrGuardado.imagen : null);
    pintarEstadoQr();
}

function configurarPermisosQr() {
    if (BI.esAdmin()) return;
    qrArchivo.disabled = true;
    qrTitular.disabled = true;
    document.getElementById('qrAcciones').classList.add('hidden');
    document.getElementById('qrAvisoRol').classList.remove('hidden');
}

qrArchivo.addEventListener('change', () => {
    const archivo = qrArchivo.files[0];
    if (!archivo) return;
    if (!TIPOS_QR.includes(archivo.type)) {
        BI.avisar('El archivo debe ser una imagen PNG, JPG o WEBP.');
        qrArchivo.value = '';
        return;
    }
    if (archivo.size > TAMANO_MAXIMO_QR) {
        BI.avisar('La imagen supera los 2 MB. Usa una captura más liviana.');
        qrArchivo.value = '';
        return;
    }
    const lector = new FileReader();
    lector.onload = () => {
        qrPendiente = lector.result;
        pintarVistaPrevia(qrPendiente, 'Vista previa: aún no se ha guardado.');
    };
    lector.readAsDataURL(archivo);
});

formQr.addEventListener('submit', async (evento) => {
    evento.preventDefault();
    const imagen = qrPendiente || (qrGuardado?.configurado ? qrGuardado.imagen : null);
    if (!imagen) {
        BI.avisar('Selecciona primero la imagen del código QR.');
        return;
    }
    try {
        qrGuardado = await BI.conBotonOcupado(document.getElementById('btnGuardarQr'), () =>
            BI.api('/pagos/qr-yape-plin', {
                metodo: 'PUT',
                datos: { imagen_base64: imagen, titular: qrTitular.value.trim() || null },
            }));
        qrPendiente = null;
        qrArchivo.value = '';
        pintarVistaPrevia(qrGuardado.imagen);
        pintarEstadoQr();
        BI.avisar('Código QR guardado. Ya aparece al cobrar con Yape / Plin.', 'exito');
    } catch (error) {
        BI.avisar(`No se pudo guardar el código QR.\n\n${error.message}`);
    }
});

btnQuitarQr.addEventListener('click', async () => {
    if (!await BI.confirmar('¿Quitar el código QR de Yape / Plin?\n\nLos vendedores ya no lo verán al cobrar.', 'Quitar')) return;
    try {
        await BI.api('/pagos/qr-yape-plin', { metodo: 'DELETE' });
        await cargarQr();
    } catch (error) {
        BI.avisar(error.message);
    }
});

// ------------------------------------------------- Usuarios y permisos
// Solo para administradores. El servidor también lo exige: un vendedor que
// llame a /usuarios recibe 403.

const tablaUsuarios = document.getElementById('tablaUsuarios');
const NOMBRES_ROL = { admin: 'Administrador', vendedor: 'Vendedor' };
let usuarios = [];

function insigniaRol(rol) {
    const color = rol === 'admin' ? 'bg-amber-50 text-amber-700' : 'bg-slate-100 text-slate-600';
    return `<span class="px-2 py-1 rounded-full text-xs font-medium ${color}">${NOMBRES_ROL[rol] || BI.escapar(rol)}</span>`;
}

async function cargarUsuarios() {
    BI.filaEstado(tablaUsuarios, 4, 'cargando');
    try {
        usuarios = await BI.api('/usuarios');
    } catch (error) {
        const { titulo, detalle } = BI.mensajeCarga(error);
        BI.filaEstado(tablaUsuarios, 4, 'error', titulo, detalle);
        return;
    }
    const yo = BI.obtenerUsuario()?.id;
    tablaUsuarios.innerHTML = usuarios.map((u) => {
        const otroRol = u.rol === 'admin' ? 'vendedor' : 'admin';
        // Botón de rol con ancho fijo: así ambos textos quedan alineados en
        // todas las filas y la papelera siempre cae en la misma columna.
        const acciones = u.id === yo
            ? '<span class="inline-block w-36 text-center text-xs text-slate-400">Tu cuenta</span><span class="inline-block w-8"></span>'
            : `<button data-al-pulsar="cambiarRol" data-argumento="${u.id}" data-argumento2="${otroRol}"
                   class="w-36 py-1.5 rounded-lg text-xs font-medium text-center transition ${otroRol === 'admin'
                       ? 'text-amber-700 bg-amber-50 hover:bg-amber-100'
                       : 'text-slate-600 bg-slate-100 hover:bg-slate-200'}">
                   ${otroRol === 'admin' ? 'Hacer administrador' : 'Pasar a vendedor'}
               </button>
               <button data-al-pulsar="pedirEliminarUsuario" data-argumento="${u.id}" title="Eliminar cuenta" aria-label="Eliminar cuenta"
                   class="w-8 h-8 inline-flex items-center justify-center text-rose-600 bg-rose-50 hover:bg-rose-100 hover:text-rose-700 rounded-lg transition">
                   <i data-lucide="trash-2" class="w-4 h-4"></i>
               </button>`;
        return `
            <tr class="hover:bg-slate-50">
                <td class="px-4 py-3 font-medium text-slate-800">${BI.escapar(u.nombre)}</td>
                <td class="px-4 py-3 text-slate-600">${BI.escapar(u.email)}</td>
                <td class="px-4 py-3 text-center">${insigniaRol(u.rol)}</td>
                <td class="px-4 py-3">
                    <div class="flex items-center justify-end gap-2">${acciones}</div>
                </td>
            </tr>`;
    }).join('');
    BI.refrescarIconos();
}

// Confirmación de borrado con ventana propia («¿Estás seguro…?»).
const modalEliminar = BI.crearModal('modalEliminarUsuario');
let usuarioPorEliminar = null;

function pedirEliminarUsuario(id) {
    usuarioPorEliminar = usuarios.find((u) => u.id === id);
    document.getElementById('eliminarNombre').textContent = usuarioPorEliminar.nombre;
    document.getElementById('eliminarEmail').textContent = usuarioPorEliminar.email;
    modalEliminar.abrir();
}

function cancelarEliminarUsuario() {
    usuarioPorEliminar = null;
    modalEliminar.cerrar();
}

async function confirmarEliminarUsuario() {
    if (!usuarioPorEliminar) return;
    const { id } = usuarioPorEliminar;
    try {
        await BI.conBotonOcupado(document.getElementById('btnConfirmarEliminar'),
            () => BI.api(`/usuarios/${id}`, { metodo: 'DELETE' }));
        cancelarEliminarUsuario();
        await cargarUsuarios();
    } catch (error) {
        cancelarEliminarUsuario();
        BI.avisar(`No se pudo eliminar la cuenta.\n\n${error.message}`);
    }
}

// Confirmación de cambio de rol con ventana propia, con el nombre de la persona.
const modalRol = BI.crearModal('modalCambiarRol');
let cambioPendiente = null;

const ESTILOS_ROL = {
    admin: {
        accion: 'hacer administrador',
        icono: 'shield-check',
        circulo: 'bg-amber-100 text-amber-600',
        boton: 'bg-amber-500 hover:bg-amber-600',
        detalle: 'Podrá cambiar precios, eliminar productos, anular ventas y gestionar otras cuentas.',
    },
    vendedor: {
        accion: 'pasar a vendedor',
        icono: 'shopping-cart',
        circulo: 'bg-indigo-100 text-indigo-600',
        boton: 'bg-indigo-600 hover:bg-indigo-700',
        detalle: 'Perderá los permisos de administrador. Podrá seguir registrando ventas, clientes y stock.',
    },
};

function cambiarRol(id, rol) {
    const usuario = usuarios.find((u) => u.id === id);
    const estilo = ESTILOS_ROL[rol];
    cambioPendiente = { id, rol };

    document.getElementById('rolAccion').textContent = estilo.accion;
    document.getElementById('rolNombre').textContent = usuario.nombre;
    document.getElementById('rolEmail').textContent = usuario.email;
    document.getElementById('rolActual').innerHTML = insigniaRol(usuario.rol);
    document.getElementById('rolNuevo').innerHTML = insigniaRol(rol);
    document.getElementById('rolDetalle').textContent = estilo.detalle;

    const circulo = document.getElementById('rolIcono');
    circulo.className = `w-12 h-12 mx-auto mb-4 rounded-full flex items-center justify-center ${estilo.circulo}`;
    circulo.innerHTML = `<i data-lucide="${estilo.icono}" class="w-6 h-6"></i>`;

    const boton = document.getElementById('btnConfirmarRol');
    boton.className = `px-4 py-2 text-sm font-medium text-white rounded-lg transition shadow-sm ${estilo.boton}`;
    boton.textContent = `Sí, ${estilo.accion}`;

    BI.refrescarIconos();
    modalRol.abrir();
}

function cancelarCambioRol() {
    cambioPendiente = null;
    modalRol.cerrar();
}

async function confirmarCambioRol() {
    if (!cambioPendiente) return;
    const { id, rol } = cambioPendiente;
    try {
        await BI.conBotonOcupado(document.getElementById('btnConfirmarRol'),
            () => BI.api(`/usuarios/${id}/rol`, { metodo: 'PATCH', datos: { rol } }));
        cancelarCambioRol();
        await cargarUsuarios();
    } catch (error) {
        cancelarCambioRol();
        BI.avisar(`No se pudo cambiar el rol.\n\n${error.message}`);
    }
}

const formUsuario = document.getElementById('formUsuario');
const modalCrearAdmin = BI.crearModal('modalCrearAdmin');
let adminPendiente = null;

async function crearUsuario(datos, boton) {
    await BI.conBotonOcupado(boton, () => BI.api('/usuarios', { metodo: 'POST', datos }));
    BI.avisar(`Cuenta creada: ${datos.email} (${NOMBRES_ROL[datos.rol]}).`, 'exito');
    formUsuario.reset();
    await cargarUsuarios();
}

formUsuario.addEventListener('submit', async (evento) => {
    evento.preventDefault();
    const datos = {
        nombre: document.getElementById('usuNombre').value.trim(),
        email: document.getElementById('usuEmail').value.trim(),
        contrasena: document.getElementById('usuContrasena').value,
        rol: document.getElementById('usuRol').value,
    };
    // Crear un administrador se confirma antes con una ventana propia.
    if (datos.rol === 'admin') {
        adminPendiente = datos;
        document.getElementById('crearAdminNombre').textContent = datos.nombre;
        document.getElementById('crearAdminEmail').textContent = datos.email;
        modalCrearAdmin.abrir();
        return;
    }
    try {
        await crearUsuario(datos, document.getElementById('btnCrearUsuario'));
    } catch (error) {
        BI.avisar(`No se pudo crear la cuenta.\n\n${error.message}`);
    }
});

function cancelarCrearAdmin() {
    adminPendiente = null;
    modalCrearAdmin.cerrar();
}

async function confirmarCrearAdmin() {
    if (!adminPendiente) return;
    const datos = adminPendiente;
    try {
        await crearUsuario(datos, document.getElementById('btnConfirmarCrearAdmin'));
        cancelarCrearAdmin();
    } catch (error) {
        cancelarCrearAdmin();
        BI.avisar(`No se pudo crear la cuenta.\n\n${error.message}`);
    }
}

if (BI.esAdmin()) {
    document.getElementById('tarjetaUsuarios').classList.remove('hidden');
    cargarUsuarios();
}

configurarPermisosQr();
cargarQr();
