// scripts/api.js
// Funciones compartidas por todas las páginas: sesión, llamadas a la API,
// formatos y mensajes de estado. Debe cargarse en el <head> de cada página.
//
// Las páginas públicas (login) lo cargan con el atributo data-publica para que
// no redirija al login.

(function () {
    const scriptActual = document.currentScript;

    // Carpeta raíz del frontend, calculada a partir de la ubicación de este
    // archivo (frontend/scripts/api.js). Sirve para redirigir desde cualquier página.
    const RAIZ_FRONTEND = new URL('../', scriptActual.src);

    // El backend sirve también el frontend, así que la API está en la misma
    // dirección, sea local o un dominio publicado. La excepción es Live Server
    // de VS Code (puerto 5500), que se usa solo al programar.
    const API_BASE = window.location.port === '5500' ? 'http://127.0.0.1:8000' : '';

    const CLAVE_TOKEN = 'token';
    const CLAVE_USUARIO = 'usuario';

    // ---------------------------------------------------------------- Sesión

    function obtenerToken() {
        return sessionStorage.getItem(CLAVE_TOKEN);
    }

    function obtenerUsuario() {
        try {
            return JSON.parse(sessionStorage.getItem(CLAVE_USUARIO)) || null;
        } catch {
            return null;
        }
    }

    function guardarSesion(token, usuario) {
        sessionStorage.setItem(CLAVE_TOKEN, token);
        sessionStorage.setItem(CLAVE_USUARIO, JSON.stringify(usuario));
    }

    function irA(ruta) {
        window.location.href = new URL(ruta, RAIZ_FRONTEND).href;
    }

    // Cierra la sesión sin preguntar (se usa también cuando la sesión expira).
    function cerrarSesion() {
        sessionStorage.removeItem(CLAVE_TOKEN);
        sessionStorage.removeItem(CLAVE_USUARIO);
        irA('login/login.html');
    }

    function esAdmin() {
        return obtenerUsuario()?.rol === 'admin';
    }

    // Botón "Cerrar sesión" del menú: pide confirmación con un modal propio.
    function logout() {
        let modal = document.getElementById('modalCerrarSesion');
        if (!modal) {
            document.body.insertAdjacentHTML('beforeend', `
                <div id="modalCerrarSesion" class="fixed inset-0 bg-slate-900/50 backdrop-blur-sm z-[60] hidden flex items-center justify-center p-4">
                    <div role="dialog" aria-modal="true" aria-labelledby="tituloCerrarSesion"
                        class="bg-white rounded-2xl shadow-xl w-full max-w-sm overflow-hidden transform transition-all duration-200 scale-95 opacity-0">
                        <div class="p-6 text-center">
                            <div class="w-12 h-12 mx-auto mb-4 rounded-full bg-rose-50 text-rose-600 flex items-center justify-center">
                                <i data-lucide="log-out" class="w-6 h-6"></i>
                            </div>
                            <h3 id="tituloCerrarSesion" class="font-bold text-slate-800 text-lg">¿Estás seguro de cerrar sesión?</h3>
                            <p class="text-sm text-slate-500 mt-1">Tendrás que ingresar tu correo y contraseña para volver a entrar.</p>
                        </div>
                        <div class="px-6 py-4 bg-slate-50 border-t border-slate-100 flex gap-3">
                            <button type="button" data-accion="cancelar" class="flex-1 px-4 py-2 text-sm font-medium text-slate-600 bg-white border border-slate-200 hover:bg-slate-100 rounded-lg transition">Cancelar</button>
                            <button type="button" data-accion="confirmar" class="flex-1 px-4 py-2 text-sm font-medium text-white bg-rose-600 hover:bg-rose-700 rounded-lg transition shadow-sm">Sí, cerrar sesión</button>
                        </div>
                    </div>
                </div>`);
            modal = document.getElementById('modalCerrarSesion');
            const contenido = modal.querySelector('[role="dialog"]');
            const cerrar = () => {
                contenido.classList.add('scale-95', 'opacity-0');
                setTimeout(() => modal.classList.add('hidden'), 150);
                document.removeEventListener('keydown', alPulsarTecla);
            };
            const alPulsarTecla = (e) => { if (e.key === 'Escape') cerrar(); };
            modal.addEventListener('click', (e) => {
                const accion = e.target.closest('[data-accion]')?.dataset.accion;
                if (accion === 'confirmar') cerrarSesion();
                else if (accion === 'cancelar' || e.target === modal) cerrar();
            });
            modal.abrir = () => {
                modal.classList.remove('hidden');
                document.addEventListener('keydown', alPulsarTecla);
                setTimeout(() => contenido.classList.remove('scale-95', 'opacity-0'), 10);
                modal.querySelector('[data-accion="cancelar"]').focus();
            };
            refrescarIconos();
        }
        modal.abrir();
    }

    // Protección de ruta: sin token no se puede ver una página interna.
    if (!scriptActual.hasAttribute('data-publica') && !obtenerToken()) {
        irA('login/login.html');
    }

    // ---------------------------------------------------------- Llamadas API

    class ErrorConexion extends Error {
        constructor() {
            super('No hay conexión a la Base de Datos.');
            this.sinConexion = true;
        }
    }

    // Con archivo: true devuelve { contenido, nombre } en lugar de JSON.
    async function api(ruta, { metodo = 'GET', datos, archivo = false } = {}) {
        const cabeceras = { Accept: 'application/json' };
        const token = obtenerToken();
        if (token) cabeceras.Authorization = `Bearer ${token}`;
        if (datos !== undefined) cabeceras['Content-Type'] = 'application/json';

        let respuesta;
        try {
            respuesta = await fetch(`${API_BASE}/api${ruta}`, {
                method: metodo,
                headers: cabeceras,
                body: datos !== undefined ? JSON.stringify(datos) : undefined,
            });
        } catch {
            // El servidor no responde (backend apagado o sin red).
            throw new ErrorConexion();
        }

        if (respuesta.status === 401 && token) {
            cerrarSesion();
            throw new Error('Tu sesión ha expirado. Vuelve a iniciar sesión.');
        }
        if (respuesta.status === 503) throw new ErrorConexion();
        if (respuesta.status === 204) return null;
        if (archivo && respuesta.ok) {
            const disposicion = respuesta.headers.get('Content-Disposition') || '';
            return {
                contenido: await respuesta.blob(),
                nombre: disposicion.match(/filename="([^"]+)"/)?.[1] || 'descarga',
            };
        }

        const cuerpo = await respuesta.json().catch(() => null);
        if (!respuesta.ok) {
            throw new Error(mensajeDeError(cuerpo) || `Error ${respuesta.status}`);
        }
        return cuerpo;
    }

    // Trae una lista completa, página por página. Se quitan los repetidos por id:
    // una venta registrada mientras tanto desplaza las páginas siguientes.
    async function apiTodo(ruta, parametros = {}) {
        const limite = 1000;
        const filas = new Map();
        for (let desplazamiento = 0; ; desplazamiento += limite) {
            const consulta = new URLSearchParams(parametros);
            consulta.set('limite', limite);
            consulta.set('desplazamiento', desplazamiento);
            const pagina = await api(`${ruta}?${consulta}`);
            for (const fila of pagina) filas.set(fila.id, fila);
            if (pagina.length < limite) return [...filas.values()];
        }
    }

    // FastAPI devuelve detail como texto o como lista de errores de validación.
    function mensajeDeError(cuerpo) {
        if (!cuerpo || !cuerpo.detail) return null;
        if (typeof cuerpo.detail === 'string') return cuerpo.detail;
        return cuerpo.detail
            .map((e) => `${(e.loc || []).slice(1).join('.')}: ${e.msg}`)
            .join('\n');
    }

    // --------------------------------------------------------------- Formatos

    const formatoMoneda = new Intl.NumberFormat('es-PE', { style: 'currency', currency: 'PEN' });
    const formatoNumero = new Intl.NumberFormat('es-PE');

    const moneda = (valor) => formatoMoneda.format(Number(valor) || 0);
    const numero = (valor) => formatoNumero.format(Number(valor) || 0);

    function fecha(valor, conHora = true) {
        if (!valor) return '—';
        const opciones = { day: '2-digit', month: 'short', year: 'numeric' };
        if (conHora) Object.assign(opciones, { hour: '2-digit', minute: '2-digit' });
        return new Date(valor).toLocaleString('es-PE', opciones);
    }

    // Fecha "AAAA-MM-DD" sin hora, interpretada como día local.
    function fechaCorta(iso, opciones = { day: '2-digit', month: 'short' }) {
        const [a, m, d] = iso.split('-').map(Number);
        return new Date(a, m - 1, d).toLocaleDateString('es-PE', opciones);
    }

    // Día actual en la computadora del usuario, "AAAA-MM-DD", para nombrar archivos.
    // (toISOString usa UTC: en Perú daría la fecha de mañana desde las 7 p. m.)
    function hoy() {
        const d = new Date();
        return [d.getFullYear(), d.getMonth() + 1, d.getDate()].map((n) => String(n).padStart(2, '0')).join('-');
    }

    const METODOS_PAGO = {
        efectivo: 'Efectivo',
        tarjeta: 'Tarjeta',
        transferencia: 'Transferencia',
        yape_plin: 'Yape / Plin',
        credito: 'Crédito',
    };
    const metodoPago = (clave) => METODOS_PAGO[clave] || clave || '—';

    function escapar(texto) {
        return String(texto ?? '').replace(/[&<>"']/g, (c) => ({
            '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
        })[c]);
    }

    function insigniaEstado(estado) {
        const estilos = {
            completado: 'bg-emerald-50 text-emerald-700',
            pendiente: 'bg-amber-50 text-amber-700',
            anulado: 'bg-rose-50 text-rose-700',
        };
        const clase = estilos[estado] || 'bg-slate-100 text-slate-600';
        const texto = estado ? estado.charAt(0).toUpperCase() + estado.slice(1) : '—';
        return `<span class="px-2 py-1 rounded-full text-xs font-medium ${clase}">${texto}</span>`;
    }

    // ------------------------------------------------- Estados de la interfaz

    const MENSAJES = {
        cargando: { icono: 'loader', titulo: 'Cargando datos…', detalle: '' },
        error: { icono: 'database', titulo: 'No hay conexión a la Base de Datos', detalle: 'Verifica que el backend y PostgreSQL estén en ejecución.' },
    };

    function bloqueEstado(tipo, titulo, detalle) {
        const base = MENSAJES[tipo] || { icono: 'inbox', titulo: '', detalle: '' };
        const t = titulo ?? base.titulo;
        const d = detalle ?? base.detalle;
        const icono = tipo === 'vacio' ? 'inbox' : base.icono;
        const giro = tipo === 'cargando' ? ' animate-spin' : '';
        return `
            <i data-lucide="${icono}" class="w-8 h-8 mx-auto mb-2 text-slate-300${giro}"></i>
            <p class="font-medium text-slate-500">${escapar(t)}</p>
            ${d ? `<p class="text-sm mt-1 text-slate-400">${escapar(d)}</p>` : ''}`;
    }

    // Muestra un mensaje dentro de un <tbody> ocupando todas las columnas.
    function filaEstado(tbody, columnas, tipo, titulo, detalle) {
        tbody.innerHTML = `<tr><td colspan="${columnas}" class="px-6 py-12 text-center">
            ${bloqueEstado(tipo, titulo, detalle)}</td></tr>`;
        refrescarIconos();
    }

    // Última fila de una tabla que no muestra todo, para que no pase inadvertido.
    function filaLimite(columnas, cantidad, limite) {
        if (cantidad < limite) return '';
        return `<tr><td colspan="${columnas}" class="px-6 py-4 text-center text-sm text-slate-500">
            Se muestran los primeros ${numero(limite)} resultados. Usa el buscador para ver otros; «Exportar» los incluye todos.</td></tr>`;
    }

    // Muestra un mensaje dentro del contenedor de un gráfico.
    function panelEstado(contenedor, tipo, titulo, detalle) {
        contenedor.classList.add('bg-slate-50', 'border', 'border-dashed', 'border-slate-200');
        contenedor.innerHTML = `<div class="h-full flex flex-col items-center justify-center text-center">
            ${bloqueEstado(tipo, titulo, detalle)}</div>`;
        refrescarIconos();
    }

    // Prepara el contenedor para dibujar un gráfico y devuelve el <canvas>.
    function prepararLienzo(contenedor) {
        contenedor.classList.remove('bg-slate-50', 'border', 'border-dashed', 'border-slate-200');
        contenedor.innerHTML = '<canvas></canvas>';
        return contenedor.querySelector('canvas');
    }

    // Escribe un KPI y le quita el color gris de "sin datos".
    function ponerKpi(id, texto) {
        const elemento = document.getElementById(id);
        if (!elemento) return;
        elemento.textContent = texto;
        elemento.classList.remove('text-slate-400');
        elemento.classList.add('text-slate-800');
    }

    function mensajeCarga(error) {
        return error.sinConexion ? MENSAJES.error : { titulo: 'No se pudieron cargar los datos', detalle: error.message };
    }

    function refrescarIconos() {
        if (window.lucide) window.lucide.createIcons();
    }

    // Retrasa una función mientras el usuario sigue escribiendo.
    function demorar(funcion, ms = 300) {
        let temporizador;
        return (...args) => {
            clearTimeout(temporizador);
            temporizador = setTimeout(() => funcion(...args), ms);
        };
    }

    // Descarga un CSV que Excel abre directamente (BOM UTF-8 y separador ";",
    // el habitual en configuraciones regionales en español).
    // Evita la "inyección de fórmulas": Excel ejecuta como fórmula cualquier
    // celda que empiece con = + - @ (o tabulador / retorno), y un cliente o
    // producto con un nombre malicioso podría aprovecharlo al abrir el reporte.
    // Se antepone un apóstrofo para que Excel lo muestre como texto. Los
    // números (incluidos los negativos) se dejan como están.
    function neutralizarFormula(valor) {
        const texto = String(valor ?? '');
        const esNumero = /^-?\d+([.,]\d+)?$/.test(texto);
        return /^[=+\-@\t\r]/.test(texto) && !esNumero ? `'${texto}` : texto;
    }

    function descargarCsv(nombreArchivo, columnas, filas) {
        const celda = (v) => `"${neutralizarFormula(v).replace(/"/g, '""')}"`;
        const lineas = [columnas.map((c) => celda(c.titulo)).join(';')];
        for (const fila of filas) lineas.push(columnas.map((c) => celda(c.valor(fila))).join(';'));
        descargarArchivo(nombreArchivo, new Blob(['﻿' + lineas.join('\r\n')], { type: 'text/csv;charset=utf-8' }));
    }

    function descargarArchivo(nombre, blob) {
        const enlace = document.createElement('a');
        enlace.href = URL.createObjectURL(blob);
        enlace.download = nombre;
        enlace.click();
        URL.revokeObjectURL(enlace.href);
    }

    // Abre y cierra un modal con la animación de escala de las páginas.
    function crearModal(idModal, idFormulario) {
        const modal = document.getElementById(idModal);
        const contenido = modal.querySelector('.transform');
        return {
            abrir() {
                modal.classList.remove('hidden');
                setTimeout(() => {
                    contenido.classList.remove('scale-95', 'opacity-0');
                    contenido.classList.add('scale-100', 'opacity-100');
                }, 10);
            },
            cerrar() {
                contenido.classList.add('scale-95', 'opacity-0');
                contenido.classList.remove('scale-100', 'opacity-100');
                setTimeout(() => {
                    modal.classList.add('hidden');
                    if (idFormulario) document.getElementById(idFormulario).reset();
                }, 200);
            },
        };
    }

    // Modales de varios pasos: muestra solo los bloques con ese data-paso.
    function mostrarPaso(idModal, paso, titulo) {
        const modal = document.getElementById(idModal);
        modal.querySelectorAll('[data-paso]').forEach((el) => { el.hidden = el.dataset.paso !== String(paso); });
        modal.querySelector('[data-titulo]').textContent = titulo;
        modal.querySelector('[data-numero-paso]').textContent = `Paso ${paso} de 2`;
    }

    // En el celular no se enfoca el buscador: abriría el teclado y taparía la lista.
    function enfocarConTeclado(campo) {
        if (matchMedia('(pointer: fine)').matches) campo.focus();
    }

    // Ventana con un formulario corto. Cada campo: { nombre, etiqueta, tipo, valor,
    // opciones: [[valor, texto]], requerido, ayuda, atributos }. "enviar" recibe los
    // datos; si falla, el mensaje se muestra dentro y no se pierde lo escrito.
    function formulario({ titulo, texto = '', campos, boton = 'Guardar', peligro = false, informativo = false, enviar, despues, alCancelar }) {
        const clase = 'block w-full px-3 py-2 border border-slate-200 rounded-lg focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 outline-none text-sm bg-white';
        const control = (c) => {
            const comunes = `id="campo_${c.nombre}" name="${c.nombre}" ${c.requerido ? 'required' : ''} ${c.atributos || ''}`;
            if (c.opciones) {
                return `<select ${comunes} class="${clase}">${c.opciones.map(([valor, etiqueta]) =>
                    `<option value="${escapar(valor)}" ${valor === c.valor ? 'selected' : ''}>${escapar(etiqueta)}</option>`).join('')}</select>`;
            }
            return `<input type="${c.tipo || 'text'}" ${comunes} value="${escapar(c.valor)}" class="${clase}">`;
        };
        const ventana = document.createElement('div');
        ventana.className = 'fixed inset-0 bg-slate-900/50 backdrop-blur-sm z-[55] flex items-center justify-center p-4';
        ventana.innerHTML = `
            <form role="dialog" aria-modal="true" aria-labelledby="tituloFormulario" class="bg-white rounded-2xl shadow-xl w-full max-w-md overflow-hidden">
                <div class="px-6 py-4 border-b border-slate-100"><h3 id="tituloFormulario" class="font-bold text-slate-800">${escapar(titulo)}</h3></div>
                <div class="p-6 space-y-4 max-h-[65vh] overflow-y-auto">
                    ${!texto ? '' : informativo
                        ? `<div class="flex gap-3 p-4 rounded-xl bg-indigo-50 text-indigo-900 text-sm"><i data-lucide="info" class="w-5 h-5 shrink-0 text-indigo-600"></i><p>${escapar(texto)}</p></div>`
                        : `<p class="text-sm text-slate-600 whitespace-pre-line">${escapar(texto)}</p>`}
                    ${campos.map((c) => (c.tipo === 'checkbox'
                        ? `<label class="flex items-center gap-2 text-sm text-slate-700"><input type="checkbox" name="${c.nombre}" class="w-4 h-4">${escapar(c.etiqueta)}</label>`
                        : `<div><label for="campo_${c.nombre}" class="block text-sm font-medium text-slate-700 mb-1">${escapar(c.etiqueta)}</label>
                            ${control(c)}${c.ayuda ? `<p class="text-xs text-slate-500 mt-1">${escapar(c.ayuda)}</p>` : ''}</div>`)).join('')}
                    <p role="alert" class="hidden px-3 py-2 rounded-lg text-sm bg-rose-50 text-rose-700 whitespace-pre-line"></p>
                </div>
                <div class="px-6 py-4 bg-slate-50 border-t border-slate-100 flex justify-end gap-3">
                    <button type="button" data-cancelar class="px-4 py-2 text-sm font-medium text-slate-600 hover:bg-slate-200 rounded-lg transition">Cancelar</button>
                    <button type="submit" class="px-4 py-2 text-sm font-medium text-white rounded-lg transition shadow-sm ${peligro ? 'bg-rose-600 hover:bg-rose-700' : 'bg-indigo-600 hover:bg-indigo-700'}">${escapar(boton)}</button>
                </div>
            </form>`;
        const form = ventana.querySelector('form');
        const aviso = ventana.querySelector('[role="alert"]');
        const cerrar = () => {
            document.removeEventListener('keydown', alPulsarTecla);
            ventana.remove();
        };
        const cancelar = () => { cerrar(); alCancelar?.(); };
        const alPulsarTecla = (e) => { if (e.key === 'Escape') cancelar(); };
        form.addEventListener('submit', async (evento) => {
            evento.preventDefault();
            const datos = Object.fromEntries(campos.map((c) => {
                const campo = form.elements[c.nombre];
                return [c.nombre, c.tipo === 'checkbox' ? campo.checked : campo.value];
            }));
            aviso.classList.add('hidden');
            let resultado;
            try {
                resultado = await conBotonOcupado(form.querySelector('[type="submit"]'), async () => enviar(datos));
            } catch (error) {
                aviso.textContent = error.message;
                aviso.classList.remove('hidden');
                return;
            }
            cerrar();
            despues?.(resultado);
        });
        ventana.querySelector('[data-cancelar]').addEventListener('click', cancelar);
        document.addEventListener('keydown', alPulsarTecla);
        document.body.append(ventana);
        refrescarIconos();
        (form.querySelector('input, select') || form.querySelector('[data-cancelar]')).focus();
    }

    // Pregunta antes de una acción. El primer párrafo es el título.
    function confirmar(mensaje, boton = 'Eliminar') {
        const [titulo, ...resto] = mensaje.split('\n\n');
        return new Promise((resolver) => {
            formulario({
                titulo, texto: resto.join('\n\n') || 'Esta acción no se puede deshacer.', campos: [], boton, peligro: true,
                enviar: () => true, despues: resolver, alCancelar: () => resolver(false),
            });
        });
    }

    // Aviso que aparece arriba a la derecha y se cierra solo. El primer párrafo va
    // resaltado. Tipos: 'atencion' (errores y datos por corregir) y 'exito'.
    function avisar(mensaje, tipo = 'atencion') {
        const exito = tipo === 'exito';
        let zona = document.getElementById('zonaAvisos');
        if (!zona) {
            zona = document.createElement('div');
            zona.id = 'zonaAvisos';
            zona.className = 'fixed top-4 inset-x-4 sm:left-auto sm:w-96 z-[70] space-y-3';
            document.body.append(zona);
        }
        // No se acumulan avisos iguales, y un éxito retira los errores anteriores.
        [...zona.children].filter((a) => exito || a.dataset.mensaje === mensaje).forEach((a) => a.remove());
        const [titulo, ...resto] = mensaje.split('\n\n');
        const aviso = document.createElement('div');
        aviso.dataset.mensaje = mensaje;
        aviso.setAttribute('role', exito ? 'status' : 'alert');
        aviso.className = 'flex items-start gap-3 p-4 bg-white rounded-xl border border-slate-200 shadow-xl text-sm';
        aviso.innerHTML = `
            <span class="p-2 rounded-lg shrink-0 ${exito ? 'bg-emerald-50 text-emerald-600' : 'bg-amber-50 text-amber-600'}">
                <i data-lucide="${exito ? 'check' : 'info'}" class="w-5 h-5"></i></span>
            <div class="flex-1 min-w-0 py-1">
                <p class="font-medium text-slate-800">${escapar(titulo)}</p>
                ${resto.length ? `<p class="mt-0.5 text-slate-600 whitespace-pre-line">${escapar(resto.join('\n'))}</p>` : ''}
            </div>
            <button type="button" aria-label="Cerrar aviso" class="p-1 text-slate-400 hover:text-slate-600"><i data-lucide="x" class="w-4 h-4"></i></button>`;
        aviso.querySelector('button').addEventListener('click', () => aviso.remove());
        zona.append(aviso);
        refrescarIconos();
        setTimeout(() => aviso.remove(), exito ? 5000 : 9000);
    }

    // Enlace para escribir por WhatsApp. Un celular peruano (9 dígitos) lleva el 51
    // delante; sin teléfono, WhatsApp deja elegir el contacto.
    function enlaceWhatsapp(telefono, texto) {
        const digitos = String(telefono || '').replace(/\D/g, '');
        const numero = digitos.length === 9 ? `51${digitos}` : digitos;
        return `https://wa.me/${numero}?text=${encodeURIComponent(texto)}`;
    }

    // Botón de acción que solo puede usar el administrador. Para otros roles se
    // muestra atenuado y desactivado, con un aviso al pasar el cursor que
    // explica por qué (el servidor también rechaza la acción).
    function botonSoloAdmin({ icono, titulo, accion, argumento, colorHover = 'rose' }) {
        if (esAdmin()) {
            return `<button type="button" ${atributosAccion(accion, argumento)} title="${escapar(titulo)}"
                class="p-1.5 text-slate-400 hover:text-${colorHover}-600 hover:bg-${colorHover}-50 rounded-lg transition">
                <i data-lucide="${icono}" class="w-4 h-4"></i></button>`;
        }
        const aviso = `${titulo}: solo el administrador puede hacerlo.`;
        return `<span title="${escapar(aviso)}" class="inline-block cursor-not-allowed">
            <button disabled aria-disabled="true" aria-label="${escapar(aviso)}"
                class="p-1.5 text-slate-300 rounded-lg pointer-events-none opacity-60">
                <i data-lucide="${icono}" class="w-4 h-4"></i></button></span>`;
    }

    // Desactiva un botón mientras dura una operación asíncrona.
    async function conBotonOcupado(boton, operacion, texto = 'Guardando…') {
        const textoOriginal = boton.innerHTML;
        boton.disabled = true;
        boton.classList.add('opacity-60', 'cursor-wait');
        boton.textContent = texto;
        try {
            return await operacion();
        } finally {
            boton.disabled = false;
            boton.classList.remove('opacity-60', 'cursor-wait');
            boton.innerHTML = textoOriginal;
        }
    }

    // Muestra en el menú lateral el nombre del usuario que inició sesión.
    function pintarPerfil() {
        const usuario = obtenerUsuario();
        if (!usuario) return;
        const iniciales = usuario.nombre.split(/\s+/).filter(Boolean).slice(0, 2)
            .map((p) => p[0].toUpperCase()).join('');
        const roles = { admin: 'Administrador', vendedor: 'Vendedor' };
        const poner = (id, texto) => { const el = document.getElementById(id); if (el) el.textContent = texto; };
        poner('perfilIniciales', iniciales);
        poner('perfilNombre', usuario.nombre);
        poner('perfilRol', roles[usuario.rol] || usuario.rol);
    }

    // Añade un botón con forma de ojo a cada campo de contraseña para mostrar u
    // ocultar lo que se escribe.
    function agregarVerContrasena() {
        document.querySelectorAll('input[type="password"]').forEach((campo) => {
            if (campo.dataset.conOjo) return;
            campo.dataset.conOjo = '1';
            campo.classList.remove('pr-3');
            campo.classList.add('pr-10');
            const contenedor = campo.parentElement;
            if (getComputedStyle(contenedor).position === 'static') contenedor.classList.add('relative');

            const boton = document.createElement('button');
            boton.type = 'button';
            boton.className = 'absolute inset-y-0 right-0 pr-3 flex items-center text-slate-400 hover:text-slate-600 focus:outline-none focus-visible:text-indigo-600';
            const pintar = () => {
                const visible = campo.type === 'text';
                boton.innerHTML = `<i data-lucide="${visible ? 'eye-off' : 'eye'}" class="w-5 h-5"></i>`;
                boton.title = visible ? 'Ocultar contraseña' : 'Mostrar contraseña';
                boton.setAttribute('aria-label', boton.title);
                boton.setAttribute('aria-pressed', String(visible));
                refrescarIconos();
            };
            boton.addEventListener('click', () => {
                campo.type = campo.type === 'password' ? 'text' : 'password';
                pintar();
                campo.focus();
            });
            // Al enviar o limpiar el formulario, la contraseña vuelve a ocultarse.
            campo.form?.addEventListener('reset', () => { campo.type = 'password'; pintar(); });
            contenedor.appendChild(boton);
            pintar();
        });
    }

    // En pantallas angostas el menú lateral se abre con un botón en la cabecera
    // (los estilos están en estilos/style.css).
    function prepararMenuMovil() {
        const menu = document.querySelector('aside');
        const cabecera = document.querySelector('main > header');
        if (!menu || !cabecera) return;
        menu.id = 'menuLateral';

        const boton = document.createElement('button');
        boton.type = 'button';
        boton.className = 'boton-menu';
        boton.setAttribute('aria-controls', menu.id);
        boton.innerHTML = '<i data-lucide="menu" class="w-6 h-6"></i>';
        cabecera.prepend(boton);

        const fondo = document.createElement('div');
        fondo.className = 'fondo-menu';
        document.body.append(fondo);

        const alternar = (abierto) => {
            document.body.classList.toggle('menu-abierto', abierto);
            boton.setAttribute('aria-expanded', String(abierto));
            boton.setAttribute('aria-label', abierto ? 'Cerrar menú' : 'Abrir menú');
        };
        alternar(false);
        boton.addEventListener('click', () => alternar(!document.body.classList.contains('menu-abierto')));
        fondo.addEventListener('click', () => alternar(false));
        menu.addEventListener('click', (e) => { if (e.target.closest('a, button')) alternar(false); });
        document.addEventListener('keydown', (e) => {
            if (e.key !== 'Escape' || !document.body.classList.contains('menu-abierto')) return;
            alternar(false);
            boton.focus();
        });
        refrescarIconos();
    }

    // Las tablas anchas se desplazan de lado en vez de quedar cortadas.
    function hacerTablasDesplazables() {
        document.querySelectorAll('main table').forEach((tabla) => {
            const marco = document.createElement('div');
            marco.className = 'tabla-desplazable';
            tabla.replaceWith(marco);
            marco.append(tabla);
        });
    }

    // Campana de la cabecera: avisos de stock, deudas y caja. El punto rojo solo
    // aparece si hay algo que atender.
    async function prepararCampana() {
        const boton = document.querySelector('[data-campana]');
        if (!boton || !obtenerToken()) return;
        let avisos;
        try {
            avisos = await api('/avisos');
        } catch {
            return; // La página ya muestra el problema de conexión.
        }
        const panel = document.createElement('div');
        panel.id = 'panelAvisos';
        panel.className = 'hidden absolute right-0 top-full mt-2 w-72 bg-white rounded-xl border border-slate-200 shadow-xl z-40 overflow-hidden';
        panel.innerHTML = avisos.map((a) => `
            <a href="${new URL(a.pagina, RAIZ_FRONTEND).href}" class="block px-4 py-3 hover:bg-slate-50 border-b border-slate-100">
                <span class="block text-sm font-medium text-slate-800">${escapar(a.titulo)}</span>
                <span class="block text-xs text-slate-500">${escapar(a.detalle)}</span>
            </a>`).join('') || '<p class="px-4 py-4 text-sm text-slate-500">Todo en orden. No hay avisos.</p>';
        boton.after(panel);
        boton.querySelector('[data-punto]').classList.toggle('hidden', !avisos.length);
        boton.setAttribute('aria-label', avisos.length ? `Avisos: ${avisos.length}` : 'Sin avisos');
        const alternar = (abierto) => {
            panel.classList.toggle('hidden', !abierto);
            boton.setAttribute('aria-expanded', String(abierto));
        };
        alternar(false);
        boton.addEventListener('click', () => alternar(panel.classList.contains('hidden')));
        document.addEventListener('click', (e) => { if (!boton.parentElement.contains(e.target)) alternar(false); });
        document.addEventListener('keydown', (e) => { if (e.key === 'Escape') alternar(false); });
    }

    document.addEventListener('DOMContentLoaded', () => {
        prepararCampana();
        prepararMenuMovil();
        hacerTablasDesplazables();
        // Enlaces del menú reservados al administrador (el servidor también lo exige).
        if (esAdmin()) document.querySelectorAll('[data-solo-admin]').forEach((el) => { el.hidden = false; });
        pintarPerfil();
        agregarVerContrasena();
    });

    // ------------------------------------------------- Acciones de los botones
    //
    // Los HTML no llevan onclick="...": el navegador tiene prohibido ejecutar
    // código escrito dentro del HTML (Content-Security-Policy del servidor). En
    // su lugar, cada botón dice qué función llamar:
    //
    //   <button data-al-pulsar="guardarVenta">               -> guardarVenta()
    //   <button data-al-pulsar="verHistorial" data-argumento="ID">  -> verHistorial('ID')
    //   <form data-al-enviar="guardarStock">  -> evita recargar la página y llama guardarStock()
    //
    // El nombre se busca primero entre las acciones registradas con
    // BI.registrarAcciones({ nombre: funcion }) y después entre las funciones
    // globales (las declaradas con "function nombre() {}" en los scripts).

    const accionesRegistradas = { logout };

    function registrarAcciones(acciones) {
        Object.assign(accionesRegistradas, acciones);
    }

    // Solo recibe los data-argumento: igual que onclick="funcion()" antes, sin
    // el evento (algunas funciones tienen parámetros con valor por defecto).
    function ejecutarAccion(nombre, elemento) {
        const funcion = Object.hasOwn(accionesRegistradas, nombre)
            ? accionesRegistradas[nombre]
            : window[nombre];
        if (typeof funcion !== 'function') {
            console.error(`No existe la acción «${nombre}» para`, elemento);
            return;
        }
        const argumentos = ['argumento', 'argumento2']
            .filter((clave) => clave in elemento.dataset)
            .map((clave) => elemento.dataset[clave]);
        return funcion(...argumentos);
    }

    // Atributos para un botón creado desde JavaScript, ya escapados.
    function atributosAccion(accion, ...argumentos) {
        const extra = argumentos.filter((a) => a !== undefined)
            .map((a, i) => ` data-argumento${i ? i + 1 : ''}="${escapar(a)}"`).join('');
        return `data-al-pulsar="${escapar(accion)}"${extra}`;
    }

    document.addEventListener('click', (evento) => {
        const elemento = evento.target.closest('[data-al-pulsar]');
        if (elemento && !elemento.disabled) ejecutarAccion(elemento.dataset.alPulsar, elemento);
    });

    document.addEventListener('submit', (evento) => {
        const formulario = evento.target.closest('form[data-al-enviar]');
        if (!formulario) return;
        evento.preventDefault();
        ejecutarAccion(formulario.dataset.alEnviar, formulario);
    });

    // Funciones globales usadas por las páginas.
    window.logout = logout;
    window.BI = {
        api, apiTodo, hoy, filaLimite, guardarSesion, obtenerUsuario, esAdmin, irA,
        moneda, numero, fecha, fechaCorta, metodoPago, escapar, insigniaEstado,
        filaEstado, panelEstado, prepararLienzo, ponerKpi, mensajeCarga,
        refrescarIconos, demorar, descargarCsv, descargarArchivo, crearModal, mostrarPaso, enfocarConTeclado, formulario, confirmar, avisar, enlaceWhatsapp, conBotonOcupado, botonSoloAdmin, registrarAcciones, atributosAccion, METODOS_PAGO,
    };
})();
