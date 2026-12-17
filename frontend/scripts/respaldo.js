// scripts/respaldo.js
// Descarga de la copia de seguridad. Solo para el administrador: el servidor
// también lo exige y vuelve a comprobar la contraseña.

lucide.createIcons();

if (!BI.esAdmin()) BI.irA('index.html');

const mensaje = document.getElementById('respaldoMensaje');

function mostrarMensaje(texto, esError) {
    mensaje.textContent = texto;
    mensaje.className = `text-sm font-medium ${esError ? 'text-rose-600' : 'text-emerald-700'}`;
}

document.getElementById('formRespaldo').addEventListener('submit', async function (evento) {
    evento.preventDefault();
    mensaje.classList.add('hidden');
    const contrasena = document.getElementById('respaldoContrasena').value;
    try {
        const { nombre, contenido } = await BI.conBotonOcupado(document.getElementById('btnRespaldo'),
            () => BI.api('/respaldo', { metodo: 'POST', datos: { contrasena }, archivo: true }), 'Generando copia…');
        BI.descargarArchivo(nombre, contenido);
        this.reset();
        mostrarMensaje(`Copia lista: ${nombre} (${BI.numero(Math.ceil(contenido.size / 1024))} KB). Revisa tus descargas.`, false);
    } catch (error) {
        mostrarMensaje(error.message, true);
    }
});
