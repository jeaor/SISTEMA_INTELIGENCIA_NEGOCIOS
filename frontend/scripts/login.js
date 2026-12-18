// scripts/login.js
// Pantalla de inicio de sesión y registro (antes estaba dentro de login.html).

lucide.createIcons();

// Si ya hay una sesión abierta, ir directo al dashboard.
if (sessionStorage.getItem('token')) {
    BI.irA('index.html');
}

const loginForm = document.getElementById('loginForm');
const registroForm = document.getElementById('registroForm');
const errorMessage = document.getElementById('errorMessage');
const errorText = document.getElementById('errorText');

const VISTAS = {
    login: { titulo: 'Bienvenido de nuevo', subtitulo: 'Ingresa a tu cuenta para ver tus métricas' },
    registro: { titulo: 'Crea tu cuenta', subtitulo: 'Regístrate para acceder al sistema' },
};

function mostrarError(texto) {
    errorText.textContent = texto;
    errorMessage.classList.remove('hidden');
}

function ocultarError() {
    errorMessage.classList.add('hidden');
}

// Alterna entre "Iniciar sesión" y "Crear cuenta". Con #registro en la
// URL (login.html#registro) se abre directamente el formulario de registro.
function mostrarVista(vista) {
    ocultarError();
    loginForm.classList.toggle('hidden', vista !== 'login');
    registroForm.classList.toggle('hidden', vista !== 'registro');
    document.getElementById('titulo').textContent = VISTAS[vista].titulo;
    document.getElementById('subtitulo').textContent = VISTAS[vista].subtitulo;
    history.replaceState(null, '', vista === 'registro' ? '#registro' : location.pathname);
    (vista === 'registro' ? document.getElementById('regNombre') : document.getElementById('email')).focus();
}

// Ejecuta el envío de un formulario con el botón deshabilitado y, si
// todo sale bien, guarda la sesión y entra al dashboard.
async function enviar(formulario, textoOcupado, ruta, datos) {
    const boton = formulario.querySelector('button[type="submit"]');
    const textoOriginal = boton.textContent;
    boton.disabled = true;
    boton.textContent = textoOcupado;
    try {
        const respuesta = await BI.api(ruta, { metodo: 'POST', datos });
        BI.guardarSesion(respuesta.token, respuesta.usuario);
        BI.irA('index.html');
    } catch (error) {
        mostrarError(error.message);
        boton.disabled = false;
        boton.textContent = textoOriginal;
    }
}

// ------------------------------------------------------------ Login
loginForm.addEventListener('submit', function (e) {
    e.preventDefault(); // Evita que la página se recargue
    ocultarError();

    const email = document.getElementById('email').value.trim();
    const password = document.getElementById('password').value;
    if (email === '' || password === '') {
        mostrarError('Por favor, ingresa tu correo y contraseña.');
        return;
    }
    // Valida las credenciales contra la tabla usuarios (hash bcrypt).
    enviar(loginForm, 'Verificando…', '/autenticacion/iniciar-sesion', { email, contrasena: password });
});

// --------------------------------------------------------- Registro
registroForm.addEventListener('submit', function (e) {
    e.preventDefault();
    ocultarError();

    const nombre = document.getElementById('regNombre').value.trim();
    const email = document.getElementById('regEmail').value.trim();
    const contrasena = document.getElementById('regPassword').value;
    const confirmacion = document.getElementById('regConfirmar').value;

    if (!nombre) {
        mostrarError('Ingresa tu nombre.');
        return;
    }
    if (contrasena.length < 8) {
        mostrarError('La contraseña debe tener al menos 8 caracteres.');
        return;
    }
    if (contrasena !== confirmacion) {
        mostrarError('Las contraseñas no coinciden.');
        return;
    }
    enviar(registroForm, 'Creando cuenta…', '/autenticacion/registro', { nombre, email, contrasena });
});

// «Crear cuenta» solo se ofrece si el servidor lo permite. Si no responde,
// se deja oculto (el servidor rechaza el registro de todos modos).
BI.api('/autenticacion/registro').then(({ habilitado }) => {
    if (!habilitado) return;
    document.getElementById('sinRegistro').classList.add('hidden');
    document.getElementById('conRegistro').classList.remove('hidden');
    if (location.hash === '#registro') mostrarVista('registro');
    window.addEventListener('hashchange', () => mostrarVista(location.hash === '#registro' ? 'registro' : 'login'));
}).catch(() => {});
