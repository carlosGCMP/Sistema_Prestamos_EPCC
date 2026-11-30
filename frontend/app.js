import { crearAcademico } from "./academico.js?v=7";
import { crearEnvio, setLoading } from "./formularios.js?v=7";
import { crearInventario } from "./inventario.js?v=7";
import { crearPoliticas } from "./politicas.js?v=7";
import { crearPrestamos } from "./prestamos.js?v=7";
import { crearReportes } from "./reportes.js?v=7";
import { crearReservas } from "./reservas.js?v=7";
import { crearSanciones } from "./sanciones.js?v=7";
import { crearSolicitud } from "./solicitud-reserva.js?v=7";
import { roleNames, showToast } from "./ui.js?v=7";
import { crearUsuarios } from "./usuarios.js?v=7";

const tokenKey = "epcc_access_token";
const activeViewKey = "epcc_active_view";
const loginView = document.querySelector("#login-view");
const appView = document.querySelector("#app-view");
let currentPerson = null;

function isAdmin() {
  return currentPerson?.is_admin === true;
}

function errorMessage(payload, fallback) {
  const detail = payload?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) return detail.map((entry) => entry.msg).join("; ");
  return fallback;
}

async function request(path, options = {}) {
  const headers = new Headers(options.headers || {});
  const token = sessionStorage.getItem(tokenKey);
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (options.body && !(options.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  let response;
  try {
    response = await fetch(path, { ...options, headers });
  } catch {
    estadoConexion(false);
    throw new Error("No se pudo conectar con la API. Comprueba que Uvicorn siga funcionando y vuelve a intentar.");
  }
  if (response.status === 204) return null;
  const payload = await response.json().catch(() => null);
  if (!response.ok) {
    if (response.status === 401 && token) logout(false);
    if (response.status === 503) estadoConexion(false);
    throw new Error(errorMessage(payload, response.status >= 500 ? "La API no pudo completar la operación; revisa la terminal del servidor." : `La solicitud falló (${response.status})`));
  }
  return payload;
}

function puedeSolicitar() {
  return ["ESTUDIANTE", "DOCENTE"].includes(currentPerson?.role);
}

function showDashboard(person) {
  currentPerson = person;
  loginView.hidden = true;
  appView.hidden = false;
  document.querySelector("#account-name").textContent = `${person.full_name} · ${roleNames[person.role] || person.role}`;
  document.querySelectorAll(".admin-only").forEach((element) => {
    element.hidden = !isAdmin();
  });
  const requester = puedeSolicitar();
  document.querySelectorAll(".requester-only").forEach((element) => {
    element.hidden = !requester;
  });
  document.querySelector("#reservations-heading").textContent = isAdmin() ? "Todas las reservas" : "Mis reservas";
  document.querySelector("#inventory-reserve-help").hidden = !requester;
  document.querySelector("#inventory-actions").hidden = !isAdmin() && !requester;
  const savedView = sessionStorage.getItem(activeViewKey) || "inventory-view";
  activateView(savedView, false);
  loadDashboard().catch((error) => showToast(error.message, true));
}

function showLogin(error = "") {
  currentPerson = null;
  sessionStorage.removeItem(activeViewKey);
  appView.hidden = true;
  loginView.hidden = false;
  const message = document.querySelector("#login-error");
  message.textContent = error;
  message.hidden = !error;
  document.querySelectorAll("tbody").forEach((body) => body.replaceChildren());
  academico.limpiar();
  politicas.limpiar();
  prestamos.limpiar();
  usuarios.limpiar();
  inventario.limpiar();
  reportes.limpiar();
  sanciones.limpiar();
  solicitud.limpiar();
  for (const dialogo of document.querySelectorAll("dialog[open]")) dialogo.close();
}

async function logout(sendRequest = true) {
  if (sendRequest && sessionStorage.getItem(tokenKey)) {
    try { await request("/auth/logout", { method: "POST" }); } catch { /* Always clear local session. */ }
  }
  sessionStorage.removeItem(tokenKey);
  showLogin();
}

function activateView(viewId, cargar = true) {
  const menu = [...document.querySelectorAll(".nav-link")].find((button) => button.dataset.view === viewId);
  // Una vista guardada puede dejar de existir o no estar permitida para esta cuenta.
  if (!menu || menu.hidden || menu.disabled) viewId = "inventory-view";
  sessionStorage.setItem(activeViewKey, viewId);
  document.querySelectorAll(".page-view").forEach((view) => { view.hidden = view.id !== viewId; });
  document.querySelectorAll(".nav-link").forEach((button) => {
    button.classList.toggle("active", button.dataset.view === viewId);
  });
  if (cargar) loadDashboard().catch((error) => showToast(error.message, true));
}

function loadDashboard() {
  const vista = sessionStorage.getItem(activeViewKey);
  return (vistas[vista] || inventario.cargar)();
}

document.querySelector("#login-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.currentTarget;
  const button = form.querySelector('button[type="submit"]');
  setLoading(button, true);
  try {
    const body = new URLSearchParams(new FormData(form));
    const payload = await request("/auth/token", { method: "POST", body, headers: { "Content-Type": "application/x-www-form-urlencoded" } });
    sessionStorage.setItem(tokenKey, payload.access_token);
    form.reset();
    const person = await request("/me");
    showDashboard(person);
  } catch (error) {
    sessionStorage.removeItem(tokenKey);
    showLogin(error.message);
  } finally { setLoading(button, false); }
});

document.querySelector("#logout-button").addEventListener("click", () => logout());
document.querySelectorAll(".nav-link").forEach((button) => {
  button.addEventListener("click", () => activateView(button.dataset.view));
});
document.querySelectorAll(".refresh-button").forEach((button) => {
  button.addEventListener("click", () => loadDashboard().then(() => showToast("Información actualizada.")).catch((error) => showToast(error.message, true)));
});

function abrirSeguimiento(persona, unidad) {
  activateView("reports-view", false);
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

const submitJsonForm = crearEnvio(request);
const personaActual = () => currentPerson;
const academico = crearAcademico({ request, submitJsonForm, isAdmin });
const politicas = crearPoliticas({ request, submitJsonForm, isAdmin, puedeSolicitar });
const reportes = crearReportes({ request, isAdmin });
const sanciones = crearSanciones({ request, isAdmin, submitJsonForm });
const usuarios = crearUsuarios({
  request, submitJsonForm, personaActual, abrirSeguimiento,
  actualizarCuenta(persona) {
    if (persona.id !== currentPerson?.id) return;
    if (persona.role !== currentPerson.role) return logout(false);
    currentPerson = persona;
    document.querySelector("#account-name").textContent = `${persona.full_name} · ${roleNames[persona.role] || persona.role}`;
  },
});
const prestamos = crearPrestamos({
  request, submitJsonForm, isAdmin, refrescar: loadDashboard,
  abrirSancion(prestamo) {
    activateView("sanctions-view", false);
    return sanciones.cargar(prestamo.id);
  },
});
const solicitud = crearSolicitud({ request, actualizarListado: () => reservas.cargar() });
const reservas = crearReservas({
  request, isAdmin, puedeSolicitar, personaActual, actualizarEntregas: prestamos.actualizarReservas,
  seleccionarOtroHorario: solicitud.elegirBien,
  async abrirEntrega(identificador) {
    activateView("loans-view", false);
    await loadDashboard();
    prestamos.seleccionarReserva(identificador);
  },
});
const inventario = crearInventario({
  request, submitJsonForm, isAdmin, puedeSolicitar,
  abrirSeguimiento: (unidad) => abrirSeguimiento(null, unidad),
  abrirReserva(unidad) {
    activateView("reservations-view");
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
  "loans-view": () => Promise.all([prestamos.cargar(), isAdmin() ? reservas.cargar() : null]),
};

for (const cerrar of document.querySelectorAll('[data-action="cerrar-modal"]')) {
  cerrar.addEventListener("click", () => cerrar.closest("dialog").close());
}

verificarConexion();
window.setInterval(verificarConexion, 15000);
window.addEventListener("offline", () => estadoConexion(false));
window.addEventListener("online", verificarConexion);

const savedToken = sessionStorage.getItem(tokenKey);
if (savedToken) {
  request("/me").then(showDashboard).catch(() => logout(false));
}
