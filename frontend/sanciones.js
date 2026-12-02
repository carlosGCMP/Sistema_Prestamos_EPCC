import { mostrarErrorFormulario } from "./formularios.js?v=17";
import { mostrarEstado, botonAccion, llenarSelector, agregarCelda, mostrarAviso, crearPaginacion } from "./interfaz.js?v=17";

export function crearSanciones({ solicitarApi, esAdministrador, enviarFormularioJson }) {
  const alta = document.querySelector("#sanction-form");
  const tabla = document.querySelector("#sanctions-table");
  const estado = document.querySelector("#sanctions-status");
  const dialogo = document.querySelector("#sanction-editor");
  const accion = document.querySelector("#sanction-action-form");
  let seleccion = null;
  let apelacion = false;
  const tipos = { ADVERTENCIA: "Advertencia", BLOQUEO_RESERVAS: "Bloqueo de reservas" };
  const opciones = { ratificar: "Ratificar", cumplir: "Marcar cumplida", anular: "Anular" };
  const ayudas = {
    ADVERTENCIA: "Deja constancia en el historial de la persona.",
    BLOQUEO_RESERVAS: "Impide enviar nuevas solicitudes y confirmar las pendientes mientras esté activo.",
  };
  const ayudaTipo = document.querySelector("#sanction-type-help");
  const actualizarAyuda = () => { ayudaTipo.textContent = ayudas[alta.elements.tipo.value]; };
  alta.elements.tipo.addEventListener("change", actualizarAyuda);
  actualizarAyuda();

  function abrir(registro, apelar) {
    seleccion = registro;
    apelacion = apelar;
    accion.reset();
    dialogo.querySelector("h2").textContent = apelar ? "Apelar sanción" : "Resolver sanción";
    document.querySelector("#sanction-context").textContent =
      `${registro.objeto} · ${registro.motivo}${registro.apelacion ? " · Apelación: " + registro.apelacion : ""}`;
    document.querySelector("#sanction-action-label").hidden = apelar;
    accion.elements.accion.disabled = apelar;
    accion.elements.accion.required = !apelar;
    const lista = registro.estado === "APELADA" ? ["ratificar", "anular"] : ["cumplir", "anular"];
    accion.elements.accion.replaceChildren(new Option("Selecciona una decisión", ""),
      ...lista.map((id) => new Option(opciones[id], id)));
    document.querySelector("#sanction-action-message").textContent = "";
    dialogo.showModal();
    (apelar ? accion.elements.motivo : accion.elements.accion).focus();
  }

  function mostrarSanciones(filas) {
    tabla.replaceChildren();
    for (const registro of filas) {
      const fila = document.createElement("tr");
      const motivo = [registro.motivo, registro.apelacion && `Apelación: ${registro.apelacion}`,
        registro.cumplimiento && `Cumplimiento: ${registro.cumplimiento}`,
        registro.decision && `Última decisión: ${registro.decision}`].filter(Boolean).join(" · ");
      for (const valor of [registro.persona, registro.objeto, tipos[registro.tipo] || registro.tipo, "", motivo]) {
        agregarCelda(fila, valor);
      }
      mostrarEstado(fila.cells[3], registro.estado);
      const acciones = agregarCelda(fila, "");
      if (registro.puede_resolver && ["ACTIVA", "APELADA"].includes(registro.estado)) {
        acciones.append(botonAccion("Resolver", () => abrir(registro, false)));
      }
      if (registro.puede_apelar) {
        acciones.append(botonAccion("Apelar", () => abrir(registro, true)));
      }
      tabla.append(fila);
    }
    estado.textContent = filas.length === 0 ? "No hay sanciones registradas." : "";
  }

  const paginacion = crearPaginacion("#sanctions-pagination",
    (parametros) => solicitarApi("/sanctions?" + new URLSearchParams(parametros)),
    mostrarSanciones, (error) => { estado.textContent = error.message; });

  async function cargar(prestamoId = null) {
    estado.textContent = "Cargando…";
    const historial = paginacion.cargar();
    if (!esAdministrador()) return historial;
    try {
      const prestamos = await solicitarApi("/loans?limit=500");
      llenarSelector(alta.elements.prestamo_id, prestamos,
        (p) => `${p.unit_code} · ${p.applicant_name} · ${p.state.replaceAll("_", " ").toLowerCase()}`, "Elegir préstamo");
      if (prestamoId) {
        if (!prestamos.some((p) => p.id === prestamoId)) {
          const [prestamo] = await solicitarApi(`/loans?loan_id=${encodeURIComponent(prestamoId)}`);
          if (prestamo) {
            alta.elements.prestamo_id.add(new Option(`#${prestamo.id} · ${prestamo.unit_code}`, prestamo.id));
            alta.elements.prestamo_id.disabled = false;
          }
        }
        alta.elements.prestamo_id.value = prestamoId;
        alta.elements.motivo.focus();
      }
      alta.querySelector('button[type="submit"]').disabled = alta.elements.prestamo_id.disabled;
    } catch (error) { mostrarAviso(error.message, true); }
    await historial;
  }

  alta.addEventListener("submit", (evento) => {
    evento.preventDefault();
    enviarFormularioJson(alta, "/sanctions", (datos) => Object.fromEntries(datos), "Sanción registrada.", async () => {
      actualizarAyuda();
      await paginacion.cargar(0);
    });
  });
  accion.addEventListener("submit", async (evento) => {
    evento.preventDefault();
    const boton = accion.querySelector('[type="submit"]');
    if (boton.disabled) return;
    boton.disabled = true;
    const mensaje = document.querySelector("#sanction-action-message");
    try {
      const datos = { motivo: accion.elements.motivo.value };
      if (!apelacion) datos.accion = accion.elements.accion.value;
      await solicitarApi(`/sanctions/${seleccion.id}/${apelacion ? "appeal" : "decision"}`, {
        method: "POST", body: JSON.stringify(datos),
      });
      dialogo.close();
      mostrarAviso(apelacion ? "Apelación enviada." : "Decisión registrada.");
      await paginacion.cargar();
    } catch (error) { mostrarErrorFormulario(accion, mensaje, error); }
    finally { boton.disabled = false; }
  });
  return { cargar, limpiar() {
    paginacion.limpiar();
    tabla.replaceChildren();
    estado.textContent = "";
    alta.reset();
    actualizarAyuda();
    if (dialogo.open) dialogo.close();
  } };
}
