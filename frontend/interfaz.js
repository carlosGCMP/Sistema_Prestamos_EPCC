export function fechaLima(valor) {
  return new Date(valor.length === 10 ? valor + "T00:00:00-05:00" : valor + "-05:00");
}

export function botonAccion(texto, accion, variante = "secondary") {
  const boton = document.createElement("button");
  boton.type = "button";
  boton.className = `button small ${variante}`;
  boton.textContent = texto;
  boton.addEventListener("click", async (evento) => {
    if (boton.disabled) return;
    boton.disabled = true;
    boton.setAttribute("aria-busy", "true");
    try { await accion(evento); }
    catch (error) { mostrarAviso(error.message, true); }
    finally {
      boton.disabled = false;
      boton.removeAttribute("aria-busy");
    }
  });
  return boton;
}

export const nombresRoles = {
  ESTUDIANTE: "Estudiante",
  DOCENTE: "Docente",
  PERSONAL_ADMINISTRATIVO: "Personal administrativo",
  ADMIN_INVENTARIO: "Administrador de inventario",
};
const etiquetasEstado = {
  SIN_ENTREGA: "Terminada sin entrega",
  SIN_REVISION: "Vencida sin revisión",
  POR_INICIAR: "Confirmada · Por iniciar",
  EN_CURSO: "Confirmada · En curso",
  DISPONIBLE: "Disponible",
  PRESTADA: "Prestada",
  MANTENIMIENTO: "Mantenimiento",
  BAJA: "Baja",
  PENDIENTE: "Solicitada",
  ACTIVO: "Prestado",
  APELADA: "Apelada",
  ANULADA: "Anulada",
  CUMPLIDA: "Cumplida",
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
const clasesEstado = {
  DISPONIBLE: "available",
  CONFIRMADA: "confirmed",
  PENDIENTE: "pending",
  ACTIVA: "active",
  ACTIVO: "loaned",
  APELADA: "pending",
  ANULADA: "cancelled",
  CUMPLIDA: "returned",
  POR_INICIAR: "confirmed",
  EN_CURSO: "confirmed",
  SIN_REVISION: "overdue",
  SIN_ENTREGA: "overdue",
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

const aviso = document.querySelector("#toast");
let temporizadorAviso;

export function mostrarAviso(mensaje, esError = false) {
  aviso.textContent = mensaje;
  aviso.classList.toggle("error-toast", esError);
  aviso.setAttribute("role", esError ? "alert" : "status");
  aviso.setAttribute("aria-live", esError ? "assertive" : "polite");
  aviso.hidden = false;
  window.clearTimeout(temporizadorAviso);
  temporizadorAviso = window.setTimeout(() => { aviso.hidden = true; }, 4200);
}

function esperarDialogo(dialogo) {
  dialogo.returnValue = "";
  return new Promise((resolver) => {
    dialogo.addEventListener("close", () => resolver(dialogo.returnValue), { once: true });
    dialogo.showModal();
  });
}

export async function pedirConfirmacion(titulo, mensaje, textoAceptar = "Aceptar") {
  const dialogo = document.querySelector("#modal-confirmar");
  dialogo.querySelector("#modal-confirmar-titulo").textContent = titulo;
  dialogo.querySelector("#modal-confirmar-mensaje").textContent = mensaje;
  dialogo.querySelector('[data-action="aceptar-modal"]').textContent = textoAceptar;
  return await esperarDialogo(dialogo) === "aceptar";
}

export async function pedirMotivo(titulo, mensaje, textoAceptar = "Aceptar") {
  const dialogo = document.querySelector("#modal-motivo");
  const campoMotivo = dialogo.querySelector("textarea");
  dialogo.querySelector("#modal-motivo-titulo").textContent = titulo;
  dialogo.querySelector("#modal-motivo-mensaje").textContent = mensaje;
  dialogo.querySelector('[data-action="aceptar-modal"]').textContent = textoAceptar;
  campoMotivo.value = "";
  campoMotivo.setCustomValidity("");
  campoMotivo.oninput = () => campoMotivo.setCustomValidity("");
  dialogo.querySelector("form").onsubmit = (evento) => {
    if (evento.submitter.value === "aceptar" && !campoMotivo.value.trim()) {
      evento.preventDefault();
      campoMotivo.setCustomValidity("Escribe un motivo.");
      campoMotivo.reportValidity();
    }
  };
  return await esperarDialogo(dialogo) === "aceptar" ? campoMotivo.value.trim() : null;
}

function textoVisible(valor) {
  return valor === null || valor === undefined || valor === "" ? "—" : String(valor);
}

export function agregarCelda(fila, valor) {
  const celda = document.createElement("td");
  celda.textContent = valor === "" ? "" : textoVisible(valor);
  fila.append(celda);
  return celda;
}

export function mostrarEstado(celda, estado) {
  const etiqueta = document.createElement("span");
  etiqueta.className = `badge ${clasesEstado[estado] || ""}`;
  etiqueta.textContent = etiquetasEstado[estado] || textoVisible(estado);
  celda.replaceChildren(etiqueta);
}

export function llenarSelector(selector, opciones, rotulo, indicacion) {
  if (!selector) return;
  const anterior = selector.value;
  selector.replaceChildren(new Option(indicacion, ""));
  for (const opcion of opciones) selector.add(new Option(rotulo(opcion), opcion.id));
  if (opciones.some((opcion) => opcion.id === anterior)) selector.value = anterior;
  selector.disabled = opciones.length === 0;
}

export function mostrarFechaLima(valor) {
  if (!valor) return "—";
  const soloFecha = /^\d{4}-\d{2}-\d{2}$/.test(valor);
  if (soloFecha) return valor.split("-").reverse().join("/");
  const fecha = new Date(valor);
  if (Number.isNaN(fecha.valueOf())) return "—";
  const partes = new Intl.DateTimeFormat("es-PE", {
    day: "2-digit", month: "2-digit", year: "numeric", hour: "2-digit", minute: "2-digit",
    hourCycle: "h23", timeZone: "America/Lima",
  }).formatToParts(fecha);
  const datos = Object.fromEntries(partes.map(({ type, value }) => [type, value]));
  return datos.day + "/" + datos.month + "/" + datos.year + " " + datos.hour + ":" + datos.minute;
}

export function textoRecortado(datos, clave) {
  return String(datos.get(clave) || "").trim();
}

export function cantidadTexto(cantidad, singular, plural = singular + "s") {
  return `${cantidad} ${cantidad === 1 ? singular : plural}`;
}

export function crearPaginacion(id, solicitarPagina, mostrarFilas, mostrarError) {
  const control = document.querySelector(id);
  const [anterior, paginaTexto, siguiente] = control.children;
  const limite = 25;
  let pagina = 0;
  let consulta = 0;

  async function cargar(destino = pagina) {
    const actual = ++consulta;
    anterior.disabled = siguiente.disabled = true;
    try {
      const filas = await solicitarPagina({ limit: limite + 1, offset: destino * limite });
      if (actual !== consulta) return;
      if (!filas.length && destino > 0) return cargar(0);
      pagina = destino;
      mostrarFilas(filas.slice(0, limite));
      anterior.disabled = pagina === 0;
      siguiente.disabled = filas.length <= limite;
      control.hidden = anterior.disabled && siguiente.disabled;
      paginaTexto.textContent = "Página " + (pagina + 1);
    } catch (error) {
      if (actual !== consulta) return;
      control.hidden = true;
      mostrarError(error);
    }
  }

  anterior.addEventListener("click", () => cargar(pagina - 1));
  siguiente.addEventListener("click", () => cargar(pagina + 1));
  return { cargar, limpiar() { consulta += 1; pagina = 0; control.hidden = true; } };
}

export function agregarFila(cuerpo, valores) {
  const fila = document.createElement("tr");
  for (const valor of valores) agregarCelda(fila, valor);
  cuerpo.append(fila);
  return fila;
}

export function botonSeguro(texto, accion) {
  return botonAccion(texto, () => Promise.resolve().then(accion).catch(
    (error) => mostrarAviso(error.message, true),
  ));
}

export function fechaLocal(valor) {
  return new Intl.DateTimeFormat("sv-SE", { timeZone: "America/Lima", dateStyle: "short", timeStyle: "short" }).format(new Date(valor)).replace(" ", "T");
}

export function mostrarDetalle(titulo, lineas) {
  const dialogo = document.querySelector("#modal-detalle");
  dialogo.querySelector("h2").textContent = titulo;
  const contenido = dialogo.querySelector("#modal-detalle-contenido");
  contenido.replaceChildren();
  for (const texto of lineas) {
    const parrafo = document.createElement("p");
    parrafo.textContent = texto;
    contenido.append(parrafo);
  }
  dialogo.showModal();
}
