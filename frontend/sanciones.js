import { mostrarErrorFormulario } from "./formularios.js?v=17";
import { mostrarEstado, botonAccion, llenarSelector, agregarCelda, mostrarAviso, crearPaginacion, mostrarFechaLima } from "./interfaz.js?v=17";

export function crearSanciones({ solicitarApi, esAdministrador, enviarFormularioJson }) {
  const alta = document.querySelector("#sanction-form");
  const tabla = document.querySelector("#sanctions-table");
  const estado = document.querySelector("#sanctions-status");
  const buscarPersonas = document.querySelector("#sanction-people-search");
  const filtroPersona = document.querySelector("#sanction-person");
  const dialogo = document.querySelector("#sanction-editor");
  const accion = document.querySelector("#sanction-action-form");
  let seleccion = null;
  let apelacion = false;
  let prestamos = [];
  let revision = 0;
  let revisionPersonas = 0;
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
      for (const valor of [mostrarFechaLima(registro.fecha), registro.persona,
        `#${registro.prestamo_id} · ${registro.objeto}`, tipos[registro.tipo] || registro.tipo, "", motivo]) {
        agregarCelda(fila, valor);
      }
      mostrarEstado(fila.cells[4], registro.estado);
      const acciones = agregarCelda(fila, "");
      if (registro.puede_resolver && ["ACTIVA", "APELADA"].includes(registro.estado)) {
        acciones.append(botonAccion("Resolver", () => abrir(registro, false)));
      }
      if (registro.puede_apelar) {
        acciones.append(botonAccion("Apelar", () => abrir(registro, true)));
      }
      tabla.append(fila);
    }
    estado.textContent = filas.length === 0
      ? (filtroPersona.value ? "Este usuario no tiene sanciones." : "No hay sanciones registradas.")
      : "";
  }

  const paginacion = crearPaginacion("#sanctions-pagination",
    (parametros) => {
      const consulta = new URLSearchParams(parametros);
      if (esAdministrador() && filtroPersona.value) consulta.set("person_id", filtroPersona.value);
      return solicitarApi(`/sanctions?${consulta}`);
    },
    mostrarSanciones, (error) => { tabla.replaceChildren(); estado.textContent = error.message; });

  function actualizarHistorial() {
    tabla.replaceChildren();
    estado.textContent = "Cargando…";
    return paginacion.cargar(0);
  }

  function filtrarTitular(prestamo) {
    const id = prestamo?.person_id || "";
    if (id && !Array.from(filtroPersona.options).some((opcion) => opcion.value === id)) {
      filtroPersona.add(new Option(prestamo.applicant_name, id));
      filtroPersona.disabled = false;
    }
    filtroPersona.value = id;
  }

  alta.elements.prestamo_id.addEventListener("change", () => {
    filtrarTitular(prestamos.find((prestamo) => prestamo.id === alta.elements.prestamo_id.value));
    actualizarHistorial();
  });
  filtroPersona.addEventListener("change", actualizarHistorial);

  async function cargarPersonas() {
    const consulta = new URLSearchParams({ search: buscarPersonas.elements.search.value.trim() });
    const carga = ++revisionPersonas;
    const personas = await solicitarApi(`/people?${consulta}`);
    if (carga !== revisionPersonas || !esAdministrador()) return;
    const anterior = filtroPersona.selectedOptions[0];
    llenarSelector(filtroPersona, personas, (persona) => persona.full_name, "Todos los usuarios");
    if (anterior?.value && !filtroPersona.value) {
      filtroPersona.add(anterior);
      filtroPersona.value = anterior.value;
    }
    filtroPersona.disabled = filtroPersona.options.length < 2;
    if (!personas.length) mostrarAviso("La búsqueda no encontró usuarios.");
  }

  buscarPersonas.addEventListener("submit", (evento) => {
    evento.preventDefault();
    cargarPersonas().catch((error) => mostrarAviso(error.message, true));
  });

  async function cargar(prestamoId = null) {
    if (!esAdministrador()) return actualizarHistorial();
    const carga = ++revision;
    try {
      const [listado] = await Promise.all([
        solicitarApi("/loans?limit=500"), cargarPersonas(),
      ]);
      if (carga !== revision || !esAdministrador()) return;
      prestamos = listado;
      if (prestamoId && !prestamos.some((p) => p.id === prestamoId)) {
        const [prestamo] = await solicitarApi(`/loans?loan_id=${encodeURIComponent(prestamoId)}`);
        if (carga !== revision || !esAdministrador()) return;
        if (prestamo) prestamos.push(prestamo);
      }
      llenarSelector(alta.elements.prestamo_id, prestamos,
         (p) => `${p.unit_code} · ${p.applicant_name} · ${p.state.replaceAll("_", " ").toLowerCase()}`, "Elegir préstamo");
      if (prestamoId) {
        alta.elements.prestamo_id.value = prestamoId;
        filtrarTitular(prestamos.find((p) => p.id === prestamoId));
        alta.elements.motivo.focus();
      }
      alta.querySelector('button[type="submit"]').disabled = alta.elements.prestamo_id.disabled;
    } catch (error) { mostrarAviso(error.message, true); }
    if (carga === revision && esAdministrador()) await actualizarHistorial();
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
    revision += 1;
    revisionPersonas += 1;
    prestamos = [];
    paginacion.limpiar();
    tabla.replaceChildren();
    estado.textContent = "";
    alta.reset();
    buscarPersonas.reset();
    llenarSelector(filtroPersona, [], () => "", "Todos los usuarios");
    actualizarAyuda();
    if (dialogo.open) dialogo.close();
  } };
}
