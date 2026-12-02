import { prepararPresentacion } from "./presentacion.js?v=27";
import { crearEnvio, indicarProcesamiento, prepararValidacion } from "./formularios.js?v=17";
import { crearInventario } from "./inventario.js?v=28";
import { crearPrestamos } from "./prestamos.js?v=28";
import { crearReportes } from "./reportes.js?v=22";
import { crearReservas } from "./reservas.js?v=17";
import { crearSanciones } from "./sanciones.js?v=28";
import { crearSolicitud } from "./solicitud-reserva.js?v=28";
import { nombresRoles, mostrarAviso } from "./interfaz.js?v=17";
import { prepararTablas } from "./tablas.js?v=18";
import { crearUsuarios } from "./usuarios.js?v=28";

const claveToken = "epcc_access_token";
const claveVistaActiva = "epcc_active_view";
const vistaIngreso = document.querySelector("#login-view");
const vistaAplicacion = document.querySelector("#app-view");
const estadoVista = document.querySelector("#view-feedback");
const enlaceInicio = document.querySelector("#breadcrumb-home");
const separadorRuta = document.querySelector("#breadcrumb-separator");
const rutaActual = document.querySelector("#breadcrumb-current");
let cuentaEnSesion = null;
let versionCarga = 0;
const limpiarTablas = prepararTablas();
prepararValidacion();
prepararPresentacion();

function esAdministrador() {
  return cuentaEnSesion?.is_admin === true;
}

function mensajeDeError(contenido, mensajeAlternativo) {
  const detalle = contenido?.detail;
  if (typeof detalle === "string") return detalle;
  if (Array.isArray(detalle)) return "Revisa los datos del formulario e inténtalo nuevamente.";
  return mensajeAlternativo;
}

async function solicitarApi(ruta, opciones = {}) {
  const cabeceras = new Headers(opciones.headers || {});
  const token = sessionStorage.getItem(claveToken);
  if (token) cabeceras.set("Authorization", `Bearer ${token}`);
  if (opciones.body && !(opciones.body instanceof FormData) && !cabeceras.has("Content-Type")) {
    cabeceras.set("Content-Type", "application/json");
  }
  let respuesta;
  try {
    respuesta = await fetch(ruta, { ...opciones, headers: cabeceras });
  } catch {
    estadoConexion(false);
    throw new Error("No se pudo conectar con el sistema. Revisa tu conexión y vuelve a intentar.");
  }
  const contenido = respuesta.status === 204 ? null : await respuesta.json().catch(() => null);
  if (token !== sessionStorage.getItem(claveToken)) {
    throw new Error("La sesión cambió. Vuelve a cargar esta vista.");
  }
  if (!respuesta.ok) {
    const sesionVencida = respuesta.status === 401 && Boolean(token);
    if (sesionVencida) {
      cerrarSesion(false, "Tu sesión expiró. Ingresa nuevamente para continuar.");
    }
    if (respuesta.status === 503) estadoConexion(false, true);
    const mensaje = mensajeDeError(contenido, respuesta.status >= 500 ? "El sistema no pudo completar la operación. Intenta nuevamente." : `La solicitud falló (${respuesta.status}).`);
    if (!vistaAplicacion.hidden && [403, 404].includes(respuesta.status)) {
      const dialogo = document.querySelector("#error-dialog");
      dialogo.dataset.codigo = String(respuesta.status);
      dialogo.querySelector("h2").textContent = respuesta.status === 403 ? "Acceso denegado" : "Recurso no encontrado";
      dialogo.querySelector("p").textContent = mensaje;
      if (!dialogo.open) dialogo.showModal();
    }
    throw Object.assign(new Error(mensaje), { sesionVencida, detalles: Array.isArray(contenido?.detail) ? contenido.detail : [] });
  }
  return contenido;
}

function puedeSolicitar() {
  return ["ESTUDIANTE", "DOCENTE"].includes(cuentaEnSesion?.role);
}

function mostrarAplicacion(persona) {
  cuentaEnSesion = persona;
  vistaIngreso.hidden = true;
  vistaAplicacion.hidden = false;
  document.querySelector("#account-name").textContent = `${persona.full_name} · ${nombresRoles[persona.role] || persona.role}`;
  document.querySelectorAll(".admin-only").forEach((elemento) => {
    elemento.hidden = !esAdministrador();
  });
  const puedeReservar = puedeSolicitar();
  document.querySelectorAll(".requester-only").forEach((elemento) => {
    elemento.hidden = !puedeReservar;
  });
  document.querySelector("#reservations-heading").textContent = esAdministrador() ? "Todas las reservas" : "Mis reservas";
  document.querySelector("#inventory-reserve-help").hidden = !puedeReservar;
  document.querySelector("#inventory-actions").hidden = !esAdministrador() && !puedeReservar;
  const vistaGuardada = sessionStorage.getItem(claveVistaActiva) || "inventory-view";
  activarVista(vistaGuardada, false);
  cargarVistaActiva().catch((error) => mostrarAviso(error.message, true));
}

function mostrarIngreso(error = "") {
  cuentaEnSesion = null;
  sessionStorage.removeItem(claveVistaActiva);
  vistaAplicacion.hidden = true;
  vistaIngreso.hidden = false;
  versionCarga += 1;
  estadoVista.textContent = "";
  document.querySelector("#toast").hidden = true;
  const mensaje = document.querySelector("#login-error");
  mensaje.textContent = error;
  mensaje.hidden = !error;
  document.querySelectorAll("tbody").forEach((cuerpo) => cuerpo.replaceChildren());
  limpiarTablas();
  prestamos.limpiar();
  usuarios.limpiar();
  inventario.limpiar();
  reportes.limpiar();
  reservas.limpiar();
  sanciones.limpiar();
  solicitud.limpiar();
  for (const dialogo of document.querySelectorAll("dialog[open]")) dialogo.close();
  (error ? mensaje : document.querySelector("#login-form input")).focus();
}

async function cerrarSesion(notificarServidor = true, mensaje = "") {
  const token = sessionStorage.getItem(claveToken);
  if (notificarServidor && token) {
    try {
      await solicitarApi("/auth/logout", { method: "POST" });
    } catch { /* La sesión local también se cierra si falla la API. */ }
    if (token !== sessionStorage.getItem(claveToken)) return;
  }
  sessionStorage.removeItem(claveToken);
  mostrarIngreso(mensaje);
}

function activarVista(vistaId, cargar = true, enfocar = cargar) {
  const menu = [...document.querySelectorAll(".nav-link")].find((boton) => boton.dataset.view === vistaId);
  // Una vista guardada puede dejar de existir o no estar permitida para esta cuenta.
  if (!menu || menu.hidden || menu.disabled) vistaId = "inventory-view";
  sessionStorage.setItem(claveVistaActiva, vistaId);
  document.querySelectorAll(".page-view").forEach((vista) => { vista.hidden = vista.id !== vistaId; });
  document.querySelectorAll(".nav-link").forEach((boton) => {
    const activa = boton.dataset.view === vistaId;
    boton.classList.toggle("active", activa);
    if (activa) boton.setAttribute("aria-current", "page");
    else boton.removeAttribute("aria-current");
  });
  enlaceInicio.hidden = separadorRuta.hidden = vistaId === "inventory-view";
  rutaActual.textContent = document.querySelector('.nav-link[aria-current="page"]').textContent;
  if (enfocar) document.getElementById(vistaId).querySelector("h1").focus();
  if (cargar) cargarVistaActiva().catch((error) => mostrarAviso(error.message, true));
}

async function cargarVistaActiva() {
  const vista = sessionStorage.getItem(claveVistaActiva);
  const carga = ++versionCarga;
  estadoVista.textContent = "Cargando información…";
  try {
    return await (vistas[vista] || inventario.cargar)();
  } finally {
    if (carga === versionCarga) estadoVista.textContent = "";
  }
}

document.querySelector("#login-form").addEventListener("submit", async (evento) => {
  evento.preventDefault();
  const formulario = evento.currentTarget;
  const boton = formulario.querySelector('button[type="submit"]');
  if (boton.disabled) return;
  indicarProcesamiento(boton, true);
  try {
    const cuerpo = new URLSearchParams(new FormData(formulario));
    const contenido = await solicitarApi("/auth/token", { method: "POST", body: cuerpo, headers: { "Content-Type": "application/x-www-form-urlencoded" } });
    sessionStorage.setItem(claveToken, contenido.access_token);
    formulario.reset();
    const persona = await solicitarApi("/me");
    mostrarAplicacion(persona);
  } catch (error) {
    if (!error.sesionVencida) {
      sessionStorage.removeItem(claveToken);
      mostrarIngreso(error.message);
    }
  } finally { indicarProcesamiento(boton, false); }
});

document.querySelector("#logout-button").addEventListener("click", () => cerrarSesion());
document.querySelectorAll(".nav-link").forEach((boton) => {
  boton.addEventListener("click", () => activarVista(boton.dataset.view));
});
document.querySelectorAll(".page-heading h1").forEach((titulo) => { titulo.tabIndex = -1; });
enlaceInicio.addEventListener("click", (evento) => {
  evento.preventDefault();
  activarVista("inventory-view");
});
document.querySelectorAll("[data-form-target]").forEach((enlace) => {
  enlace.addEventListener("click", (evento) => {
    evento.preventDefault();
    const form = document.getElementById(enlace.dataset.formTarget);
    form.scrollIntoView({ block: "center" });
    const campo = [...form.elements].find((elemento) => elemento.matches("input, select, textarea") && !elemento.disabled && elemento.getClientRects().length);
    if (campo) campo.focus({ preventScroll: true });
  });
});
document.querySelectorAll(".refresh-button").forEach((boton) => {
  boton.addEventListener("click", () => cargarVistaActiva().then(() => mostrarAviso("Información actualizada.")).catch((error) => mostrarAviso(error.message, true)));
});

function abrirSeguimiento(persona, unidad) {
  activarVista("reports-view", false);
  return reportes.abrir(persona, unidad);
}

function estadoConexion(disponible, mantenimiento = false) {
  for (const aviso of document.querySelectorAll("[data-maintenance]")) aviso.hidden = !mantenimiento;
  document.querySelector("#api-status").textContent = mantenimiento ? "Servicio en mantenimiento" : disponible ? "Sistema disponible" : "Sistema sin conexión";
  document.querySelector("#api-status-dot").classList.toggle("offline", !disponible);
}

async function verificarConexion() {
  try {
    const respuesta = await fetch("/health/ready", { signal: AbortSignal.timeout(5000) });
    const datos = await respuesta.json();
    estadoConexion(respuesta.ok && datos.status === "ready", respuesta.status === 503);
  } catch { estadoConexion(false); }
}

const enviarFormularioJson = crearEnvio(solicitarApi);
const personaActual = () => cuentaEnSesion;
const reportes = crearReportes({ solicitarApi, esAdministrador });
const sanciones = crearSanciones({ solicitarApi, esAdministrador, enviarFormularioJson });
const usuarios = crearUsuarios({
  solicitarApi, enviarFormularioJson, personaActual, abrirSeguimiento,
  actualizarCuenta(persona) {
    if (persona.id !== cuentaEnSesion?.id) return;
    if (persona.role !== cuentaEnSesion.role) return cerrarSesion(false);
    cuentaEnSesion = persona;
    document.querySelector("#account-name").textContent = `${persona.full_name} · ${nombresRoles[persona.role] || persona.role}`;
  },
});
const prestamos = crearPrestamos({
  solicitarApi, enviarFormularioJson, esAdministrador, refrescar: cargarVistaActiva,
  abrirSancion(prestamo) {
    activarVista("sanctions-view", false);
    return sanciones.cargar(prestamo.id);
  },
});
const solicitud = crearSolicitud({ solicitarApi, actualizarListado: () => reservas.cargar(0) });
const reservas = crearReservas({
  solicitarApi, esAdministrador, puedeSolicitar, personaActual,
  seleccionarOtroHorario: solicitud.elegirBien,
  async abrirEntrega(identificador) {
    activarVista("loans-view", false);
    await cargarVistaActiva();
    prestamos.seleccionarReserva(identificador);
  },
});
const inventario = crearInventario({
  solicitarApi, enviarFormularioJson, esAdministrador, puedeSolicitar,
  abrirSeguimiento: (unidad) => abrirSeguimiento(null, unidad),
  abrirReserva(unidad) {
    activarVista("reservations-view");
    solicitud.elegirBien(unidad);
  },
});
const vistas = {
  "reports-view": reportes.abrir,
  "sanctions-view": sanciones.cargar,
  "people-view": usuarios.cargar,
  "reservations-view": () => Promise.all([
    reservas.cargar(), puedeSolicitar() ? solicitud.cargarBienes() : null,
  ]),
  "loans-view": () => Promise.all([prestamos.cargar(), esAdministrador() ? prestamos.cargarEntregas() : null]),
};

for (const cerrar of document.querySelectorAll('[data-action="cerrar-modal"]')) {
  cerrar.addEventListener("click", () => cerrar.closest("dialog").close());
}

for (const boton of document.querySelectorAll("[data-check-connection]")) {
  boton.addEventListener("click", async () => {
    boton.disabled = true;
    try { await verificarConexion(); }
    finally { boton.disabled = false; }
  });
}

verificarConexion();
window.setInterval(verificarConexion, 15000);
window.addEventListener("offline", () => estadoConexion(false));
window.addEventListener("online", verificarConexion);

const tokenGuardado = sessionStorage.getItem(claveToken);
if (tokenGuardado) {
  solicitarApi("/me").then(mostrarAplicacion).catch((error) => {
    if (sessionStorage.getItem(claveToken)) cerrarSesion(false, error.message);
  });
}
