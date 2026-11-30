export function fechaLima(valor) {
  return new Date(valor.length === 10 ? valor + "T00:00:00-05:00" : valor + "-05:00");
}

export function botonAccion(texto, accion, variante = "secondary") {
  const boton = document.createElement("button");
  boton.type = "button";
  boton.className = `button small ${variante}`;
  boton.textContent = texto;
  boton.addEventListener("click", accion);
  return boton;
}

export const roleNames = {
  ESTUDIANTE: "Estudiante",
  DOCENTE: "Docente",
  PERSONAL_ADMINISTRATIVO: "Personal administrativo",
  ADMIN_INVENTARIO: "Administrador de inventario",
};
const stateNames = {
  SIN_ENTREGA: "Terminada sin entrega",
  SIN_REVISION: "Vencida sin revisión",
  POR_INICIAR: "Confirmada · Por iniciar",
  EN_CURSO: "Confirmada · En curso",
  DISPONIBLE: "Disponible",
  PRESTADA: "Prestada",
  MANTENIMIENTO: "Mantenimiento",
  BAJA: "Baja",
  PENDIENTE: "Pendiente",
  CONFIRMADA: "Confirmada",
  RECHAZADA: "Rechazada",
  CANCELADA: "Cancelada",
  ATENDIDA: "Atendida",
  VENCIDA: "Vencida",
  ACTIVA: "Activa",
  INACTIVA: "Inactiva",
  VENCIDO: "Vencido",
  DEVUELTO: "Devuelto",
  CERRADO_POR_PERDIDA: "Cerrado por pérdida",
};
const stateClasses = {
  DISPONIBLE: "available",
  CONFIRMADA: "confirmed",
  PENDIENTE: "pending",
  ACTIVA: "active",
  INACTIVA: "inactive",
  PRESTADA: "loaned",
  BAJA: "retired",
  RECHAZADA: "rejected",
  CANCELADA: "cancelled",
  ATENDIDA: "returned",
  VENCIDA: "overdue",
  VENCIDO: "overdue",
  DEVUELTO: "returned",
  CERRADO_POR_PERDIDA: "lost",
};

const toast = document.querySelector("#toast");
let refreshToastTimer;

export function showToast(message, isError = false) {
  toast.textContent = message;
  toast.classList.toggle("error-toast", isError);
  toast.hidden = false;
  window.clearTimeout(refreshToastTimer);
  refreshToastTimer = window.setTimeout(() => { toast.hidden = true; }, 4200);
}

function esperarDialogo(dialogo) {
  dialogo.returnValue = "";
  return new Promise((resolve) => {
    dialogo.addEventListener("close", () => resolve(dialogo.returnValue), { once: true });
    dialogo.showModal();
  });
}

export async function askConfirmation(title, message, acceptText = "Aceptar") {
  const modal = document.querySelector("#modal-confirmar");
  modal.querySelector("#modal-confirmar-titulo").textContent = title;
  modal.querySelector("#modal-confirmar-mensaje").textContent = message;
  modal.querySelector('[data-action="aceptar-modal"]').textContent = acceptText;
  return await esperarDialogo(modal) === "aceptar";
}

export async function askReason(title, message, acceptText = "Aceptar") {
  const modal = document.querySelector("#modal-motivo");
  const textarea = modal.querySelector("textarea");
  modal.querySelector("#modal-motivo-titulo").textContent = title;
  modal.querySelector("#modal-motivo-mensaje").textContent = message;
  modal.querySelector('[data-action="aceptar-modal"]').textContent = acceptText;
  textarea.value = "";
  textarea.setCustomValidity("");
  textarea.oninput = () => textarea.setCustomValidity("");
  modal.querySelector("form").onsubmit = (evento) => {
    if (evento.submitter.value === "aceptar" && !textarea.value.trim()) {
      evento.preventDefault();
      textarea.setCustomValidity("Escribe un motivo.");
      textarea.reportValidity();
    }
  };
  return await esperarDialogo(modal) === "aceptar" ? textarea.value.trim() : null;
}

function escapeForDisplay(value) {
  return value === null || value === undefined || value === "" ? "—" : String(value);
}

export function makeCell(row, value) {
  const cell = document.createElement("td");
  cell.textContent = value === "" ? "" : escapeForDisplay(value);
  row.append(cell);
  return cell;
}

export function addBadge(cell, state) {
  const badge = document.createElement("span");
  badge.className = `badge ${stateClasses[state] || ""}`;
  badge.textContent = stateNames[state] || escapeForDisplay(state);
  cell.replaceChildren(badge);
}

export function fillSelect(select, items, labelFor, placeholder) {
  if (!select) return;
  const previous = select.value;
  select.replaceChildren(new Option(placeholder, ""));
  for (const item of items) select.add(new Option(labelFor(item), item.id));
  if (items.some((item) => item.id === previous)) select.value = previous;
  select.disabled = items.length === 0;
}

export function dateLabel(value) {
  if (!value) return "—";
  const date = new Date(value);
  return Number.isNaN(date.valueOf()) ? value : new Intl.DateTimeFormat("es-PE", { dateStyle: "medium", timeStyle: "short", timeZone: "America/Lima" }).format(date);
}

export function requiredText(formData, key) {
  return String(formData.get(key) || "").trim();
}

export function cantidadTexto(cantidad, singular, plural = singular + "s") {
  return `${cantidad} ${cantidad === 1 ? singular : plural}`;
}

export function agregarFila(cuerpo, valores) {
  const fila = document.createElement("tr");
  for (const valor of valores) makeCell(fila, valor);
  cuerpo.append(fila);
  return fila;
}

export function botonSeguro(texto, accion) {
  return botonAccion(texto, () => Promise.resolve().then(accion).catch(
    (error) => showToast(error.message, true),
  ));
}

export function fechaLocal(valor) {
  return new Intl.DateTimeFormat("sv-SE", { timeZone: "America/Lima", dateStyle: "short", timeStyle: "short" }).format(new Date(valor)).replace(" ", "T");
}

export function mostrarDetalle(titulo, lineas) {
  const modal = document.querySelector("#modal-detalle");
  modal.querySelector("h2").textContent = titulo;
  const contenido = modal.querySelector("#modal-detalle-contenido");
  contenido.replaceChildren();
  for (const texto of lineas) {
    const parrafo = document.createElement("p");
    parrafo.textContent = texto;
    contenido.append(parrafo);
  }
  modal.showModal();
}
