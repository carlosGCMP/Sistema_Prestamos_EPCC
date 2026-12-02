import { mostrarAviso } from "./interfaz.js?v=17";

export function indicarProcesamiento(boton, procesando) {
  if (procesando) {
    boton.dataset.textoAnterior = boton.textContent;
    boton.textContent = "Procesando…";
  } else {
    boton.textContent = boton.dataset.textoAnterior;
    delete boton.dataset.textoAnterior;
  }
  boton.disabled = procesando;
  boton.setAttribute("aria-busy", String(procesando));
}

export function leerAccesorios(valor) {
  return String(valor ?? "").split(",").map((accesorio) => accesorio.trim()).filter(Boolean);
}

let secuencia = 0;
const mensajes = new WeakMap();
const alias = { delivered_condition: "condicion_entrega", origin_reservation_id: "reservation_id", due_at: "due_date" };

function limpiarCampo(campo) {
  const mensaje = mensajes.get(campo);
  if (!mensaje) return;
  const ids = (campo.getAttribute("aria-describedby") || "").split(/\s+/).filter((id) => id && id !== mensaje.id);
  if (ids.length) campo.setAttribute("aria-describedby", ids.join(" "));
  else campo.removeAttribute("aria-describedby");
  campo.removeAttribute("aria-invalid");
  mensaje.remove();
  mensajes.delete(campo);
}

function errorCampo(campo, texto) {
  limpiarCampo(campo);
  const ayuda = document.createElement("small");
  ayuda.id = "campo-error-" + (++secuencia);
  ayuda.className = "field-error";
  ayuda.textContent = texto;
  campo.after(ayuda);
  campo.setAttribute("aria-invalid", "true");
  campo.setAttribute("aria-describedby", [campo.getAttribute("aria-describedby"), ayuda.id].filter(Boolean).join(" "));
  mensajes.set(campo, ayuda);
}

function detalleValidacion(campo) {
  const v = campo.validity;
  if (v.valueMissing) return campo.matches("select") ? "Selecciona una opción." : "Completa este campo.";
  if (v.typeMismatch) return "Revisa el formato del dato.";
  if (v.tooShort) return "Escribe al menos " + campo.minLength + " caracteres.";
  if (v.tooLong) return "Escribe como máximo " + campo.maxLength + " caracteres.";
  if (v.rangeUnderflow || v.rangeOverflow) return "Ingresa un valor dentro del rango permitido.";
  return v.customError ? campo.validationMessage : "Revisa el valor ingresado.";
}

export function prepararValidacion() {
  document.addEventListener("invalid", ({ target }) => {
    if (target.form && target.form.method !== "dialog") errorCampo(target, detalleValidacion(target));
  }, true);
  for (const evento of ["input", "change"]) {
    document.addEventListener(evento, ({ target }) => limpiarCampo(target));
  }
  document.addEventListener("reset", ({ target }) => {
    Array.from(target.elements || []).forEach(limpiarCampo);
  });
}

export function mostrarErrorFormulario(formulario, mensaje, error) {
  const afectados = new Set();
  for (const detalle of error.detalles || []) {
    const nombre = detalle.loc?.at(-1);
    const campo = formulario.elements.namedItem(alias[nombre] || nombre || "");
    if (!(campo instanceof HTMLElement) || campo.disabled || afectados.has(campo)) continue;
    errorCampo(campo, detalle.msg.startsWith("Value error, ") ? detalle.msg.slice(13) : detalleValidacion(campo));
    afectados.add(campo);
  }
  const primero = [...formulario.elements].find((campo) => afectados.has(campo) && !campo.closest("[hidden]"));
  mensaje.textContent = primero ? "Revisa los campos indicados." : error.message;
  mensaje.hidden = false;
  mensaje.tabIndex = -1;
  if (primero) {
    const detalles = primero.closest("details");
    if (detalles) detalles.open = true;
    primero.focus();
  } else mensaje.focus();
}

function mensajeFormulario(formulario, boton) {
  let mensaje = formulario.querySelector("[data-form-message]");
  if (mensaje) return mensaje;
  mensaje = document.createElement("p");
  mensaje.dataset.formMessage = "";
  mensaje.className = "wide-field form-message";
  mensaje.setAttribute("role", "alert");
  mensaje.tabIndex = -1;
  mensaje.hidden = true;
  boton.before(mensaje);
  formulario.addEventListener("input", () => { mensaje.hidden = true; });
  formulario.addEventListener("reset", () => { mensaje.hidden = true; });
  return mensaje;
}

// Los formularios de alta comparten el envío JSON y conservan los datos ante un error.
export function crearEnvio(solicitarApi) {
  return async function enviarFormularioJson(formulario, ruta, convertir, confirmacion, refrescar) {
    const boton = formulario.querySelector('button[type="submit"]');
    if (boton.disabled) return;
    const mensaje = mensajeFormulario(formulario, boton);
    mensaje.hidden = true;
    indicarProcesamiento(boton, true);
    try {
      const datos = convertir(new FormData(formulario));
      await solicitarApi(ruta, { method: "POST", body: JSON.stringify(datos) });
      formulario.reset();
    } catch (error) {
      mostrarErrorFormulario(formulario, mensaje, error);
      return;
    } finally {
      indicarProcesamiento(boton, false);
    }
    try {
      await refrescar?.();
      mostrarAviso(confirmacion);
    } catch {
      mostrarAviso(`${confirmacion} Pulsa Actualizar para recargar la vista.`, true);
    }
  };
}
