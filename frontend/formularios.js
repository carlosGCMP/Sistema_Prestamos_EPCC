import { mostrarAviso } from "./interfaz.js?v=14";

export function indicarProcesamiento(boton, procesando) {
  if (procesando) {
    boton.dataset.textoAnterior = boton.textContent;
    boton.textContent = "Procesando…";
  } else {
    boton.textContent = boton.dataset.textoAnterior;
    delete boton.dataset.textoAnterior;
  }
  boton.disabled = procesando;
}

export function leerAccesorios(valor) {
  return String(valor ?? "").split(",").map((accesorio) => accesorio.trim()).filter(Boolean);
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
      mensaje.textContent = error.message;
      mensaje.hidden = false;
      mensaje.focus();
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
