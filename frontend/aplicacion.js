import { crearAcademico } from "./academico.js?v=14";
import { crearEnvio, indicarProcesamiento } from "./formularios.js?v=14";
import { crearInventario } from "./inventario.js?v=14";
import { crearPoliticas } from "./politicas.js?v=14";
import { crearPrestamos } from "./prestamos.js?v=14";
import { crearReportes } from "./reportes.js?v=14";
import { crearReservas } from "./reservas.js?v=14";
import { crearSanciones } from "./sanciones.js?v=14";
import { crearSolicitud } from "./solicitud-reserva.js?v=14";
import { nombresRoles, mostrarAviso } from "./interfaz.js?v=14";
import { crearUsuarios } from "./usuarios.js?v=14";

const claveToken = "epcc_access_token";
const claveVistaActiva = "epcc_active_view";
const vistaIngreso = document.querySelector("#login-view");
const vistaAplicacion = document.querySelector("#app-view");
let cuentaEnSesion = null;

function esAdministrador() {
  return cuentaEnSesion?.is_admin === true;
}

function mensajeDeError(contenido, mensajeAlternativo) {
  const detalle = contenido?.detail;
  if (typeof detalle === "string") return detalle;
  if (Array.isArray(detalle)) return detalle.map((entrada) => entrada.msg).join("; ");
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
    throw new Error("No se pudo conectar con la API. Comprueba que Uvicorn siga funcionando y vuelve a intentar.");
  }
  const contenido = respuesta.status === 204 ? null : await respuesta.json().catch(() => null);
  if (token !== sessionStorage.getItem(claveToken)) {
    throw new Error("La sesión cambió. Vuelve a cargar esta vista.");
  }
  if (!respuesta.ok) {
    if (respuesta.status === 401 && token) cerrarSesion(false);
    if (respuesta.status === 503) estadoConexion(false);
    throw new Error(mensajeDeError(contenido, respuesta.status >= 500 ? "La API no pudo completar la operación; revisa la terminal del servidor." : `La solicitud falló (${respuesta.status})`));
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
  const mensaje = document.querySelector("#login-error");
  mensaje.textContent = error;
  mensaje.hidden = !error;
  document.querySelectorAll("tbody").forEach((cuerpo) => cuerpo.replaceChildren());
  academico.limpiar();
  politicas.limpiar();
  prestamos.limpiar();
  usuarios.limpiar();
  inventario.limpiar();
  reportes.limpiar();
  reservas.limpiar();
  sanciones.limpiar();
  solicitud.limpiar();
  for (const dialogo of document.querySelectorAll("dialog[open]")) dialogo.close();
}

async function cerrarSesion(notificarServidor = true) {
  const token = sessionStorage.getItem(claveToken);
  if (notificarServidor && token) {
    try {
      await solicitarApi("/auth/logout", { method: "POST" });
    } catch { /* La sesión local también se cierra si falla la API. */ }
    if (token !== sessionStorage.getItem(claveToken)) return;
  }
  sessionStorage.removeItem(claveToken);
  mostrarIngreso();
}

function activarVista(vistaId, cargar = true) {
  const menu = [...document.querySelectorAll(".nav-link")].find((boton) => boton.dataset.view === vistaId);
  // Una vista guardada puede dejar de existir o no estar permitida para esta cuenta.
  if (!menu || menu.hidden || menu.disabled) vistaId = "inventory-view";
  sessionStorage.setItem(claveVistaActiva, vistaId);
  document.querySelectorAll(".page-view").forEach((vista) => { vista.hidden = vista.id !== vistaId; });
  document.querySelectorAll(".nav-link").forEach((boton) => {
    boton.classList.toggle("active", boton.dataset.view === vistaId);
  });
  if (cargar) cargarVistaActiva().catch((error) => mostrarAviso(error.message, true));
}

function cargarVistaActiva() {
  const vista = sessionStorage.getItem(claveVistaActiva);
  return (vistas[vista] || inventario.cargar)();
}

document.querySelector("#login-form").addEventListener("submit", async (evento) => {
  evento.preventDefault();
  const formulario = evento.currentTarget;
  const boton = formulario.querySelector('button[type="submit"]');
  indicarProcesamiento(boton, true);
  try {
    const cuerpo = new URLSearchParams(new FormData(formulario));
    const contenido = await solicitarApi("/auth/token", { method: "POST", body: cuerpo, headers: { "Content-Type": "application/x-www-form-urlencoded" } });
    sessionStorage.setItem(claveToken, contenido.access_token);
    formulario.reset();
    const persona = await solicitarApi("/me");
    mostrarAplicacion(persona);
  } catch (error) {
    sessionStorage.removeItem(claveToken);
    mostrarIngreso(error.message);
  } finally { indicarProcesamiento(boton, false); }
});

document.querySelector("#logout-button").addEventListener("click", () => cerrarSesion());
document.querySelectorAll(".nav-link").forEach((boton) => {
  boton.addEventListener("click", () => activarVista(boton.dataset.view));
});
document.querySelectorAll(".refresh-button").forEach((boton) => {
  boton.addEventListener("click", () => cargarVistaActiva().then(() => mostrarAviso("Información actualizada.")).catch((error) => mostrarAviso(error.message, true)));
});

function abrirSeguimiento(persona, unidad) {
  activarVista("reports-view", false);
  return reportes.abrir(persona, unidad);
}

function estadoConexion(disponible) {
  document.querySelector("#api-status").textContent = disponible ? "API disponible" : "API sin conexión";
  document.querySelector("#api-status-dot").classList.toggle("offline", !disponible);
}

async function verificarConexion() {
  try {
    const respuesta = await fetch("/health/ready", { signal: AbortSignal.timeout(5000) });
    const datos = await respuesta.json();
    estadoConexion(respuesta.ok && datos.status === "ready");
  } catch { estadoConexion(false); }
}

const enviarFormularioJson = crearEnvio(solicitarApi);
const personaActual = () => cuentaEnSesion;
const academico = crearAcademico({ solicitarApi, enviarFormularioJson, esAdministrador });
const politicas = crearPoliticas({ solicitarApi, enviarFormularioJson, esAdministrador, puedeSolicitar });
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
  "academic-view": academico.cargar,
  "policies-view": politicas.cargar,
  "reservations-view": () => Promise.all([
    reservas.cargar(), puedeSolicitar() ? solicitud.cargarBienes() : null,
  ]),
  "loans-view": () => Promise.all([prestamos.cargar(), esAdministrador() ? prestamos.cargarEntregas() : null]),
};

for (const cerrar of document.querySelectorAll('[data-action="cerrar-modal"]')) {
  cerrar.addEventListener("click", () => cerrar.closest("dialog").close());
}

verificarConexion();
window.setInterval(verificarConexion, 15000);
window.addEventListener("offline", () => estadoConexion(false));
window.addEventListener("online", verificarConexion);

const tokenGuardado = sessionStorage.getItem(claveToken);
if (tokenGuardado) {
  solicitarApi("/me").then(mostrarAplicacion).catch(() => cerrarSesion(false));
}
