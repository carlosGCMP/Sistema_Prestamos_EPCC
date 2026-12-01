import { leerAccesorios } from "./formularios.js?v=9";
import {
  agregarFila, botonSeguro as boton, cantidadTexto, mostrarFechaLima, fechaLima, fechaLocal, llenarSelector, agregarCelda,
  mostrarDetalle, mostrarAviso,
} from "./interfaz.js?v=9";

export function crearPrestamos({ solicitarApi, enviarFormularioJson, esAdministrador, refrescar, abrirSancion }) {
  let reservas = [];

  async function cargarEntregas() {
    actualizarReservas(await solicitarApi("/reservations?phase=EN_CURSO&limit=500"));
  }

  function actualizarReservas(filas) {
    reservas = filas;
    const vigentes = filas.filter((reserva) => reserva.operational_state === "EN_CURSO");
    const control = formularioPrestamo.elements.reservation_id;
    const anterior = control.value;
    llenarSelector(control, vigentes,
      (reserva) => `${reserva.unit_code} · ${reserva.unit_name} · ${reserva.applicant_name}`,
      vigentes.length ? "Selecciona una reserva" : "Sin entregas disponibles ahora");
    if (vigentes.length === 1) control.value = vigentes[0].id;
    if (!control.value || control.value !== anterior) actualizarVencimiento();
    altaPrestamo.disabled = vigentes.length === 0;
  }

  const formularioPrestamo = document.querySelector("#loan-form");
  const altaPrestamo = formularioPrestamo.querySelector('button[type="submit"]');
  const reservaElegida = () => reservas.find((fila) => fila.id === formularioPrestamo.elements.reservation_id.value);
  function actualizarVencimiento() {
    const reserva = reservaElegida();
    const fecha = formularioPrestamo.elements.due_date;
    fecha.value = reserva ? fechaLocal(reserva.ends_at) : "";
    fecha.max = fecha.value;
    document.querySelector("#loan-due-summary").textContent = reserva
      ? `Devolución prevista al final de la reserva · ${mostrarFechaLima(reserva.ends_at)}`
      : "Aquí aparecen las reservas confirmadas cuando empieza su horario de retiro. Pulsa Actualizar para consultar.";
  }
  formularioPrestamo.elements.reservation_id.addEventListener("change", actualizarVencimiento);
  formularioPrestamo.elements.due_date.addEventListener("change", () => {
    const reserva = reservaElegida();
    if (!reserva) return;
    const valor = formularioPrestamo.elements.due_date.value;
    document.querySelector("#loan-due-summary").textContent =
      `Devolución prevista · ${mostrarFechaLima(valor ? fechaLima(valor) : reserva.ends_at)}`;
  });
  formularioPrestamo.addEventListener("submit", async (evento) => {
    evento.preventDefault();
    const reserva = reservaElegida();
    if (altaPrestamo.disabled || !reserva) return;
    await enviarFormularioJson(formularioPrestamo, "/loans", (datos) => {
      const fecha = datos.get("due_date");
      return {
        origin_reservation_id: reserva.id,
        due_at: fecha && fecha !== fechaLocal(reserva.ends_at) ? fechaLima(fecha).toISOString() : reserva.ends_at,
        use_mode: datos.get("modalidad_uso"),
        delivered_condition: String(datos.get("condicion_entrega")).trim(),
        delivered_accessories: leerAccesorios(datos.get("accesorios_entregados")),
        notes: String(datos.get("notes")).trim() || null,
      };
    }, "Préstamo entregado.", refrescar);
    altaPrestamo.disabled = formularioPrestamo.elements.reservation_id.disabled;
  });

  const modalDevolucion = document.querySelector("#modal-devolver");
  const formularioDevolucion = document.querySelector("#return-form");
  const errorDevolucion = document.querySelector("#return-error");

  function abrirDevolucion(prestamo) {
    formularioDevolucion.reset();
    document.querySelector("#return-time").open = false;
    document.querySelector("#return-accessories").textContent =
      `Accesorios entregados: ${prestamo.delivered_accessories.join(", ") || "Ninguno"}`;
    errorDevolucion.textContent = "";
    errorDevolucion.hidden = true;
    document.querySelector("#return-copy").onclick = () => {
      formularioDevolucion.elements.accessories.value = prestamo.delivered_accessories.join(", ");
      const condicion = formularioDevolucion.elements.condition;
      if (prestamo.delivered_condition.length <= condicion.maxLength) condicion.value = prestamo.delivered_condition;
      condicion.focus();
    };
    formularioDevolucion.onsubmit = async (evento) => {
      evento.preventDefault();
      const datos = new FormData(formularioDevolucion);
      const aceptar = evento.submitter || formularioDevolucion.querySelector('[type="submit"]');
      if (aceptar.disabled) return;
      aceptar.disabled = true;
      errorDevolucion.hidden = true;
      try {
        const condicion = datos.get("condition").trim();
        if (condicion.length < 2) throw new Error("Indica la condición del bien con al menos dos caracteres.");
        const fecha = datos.get("returned_at");
        await solicitarApi(`/loans/${prestamo.id}/return`, { method: "POST", body: JSON.stringify({
          condition: condicion,
          accessories: leerAccesorios(datos.get("accessories")),
          disposition: datos.get("disposition"),
          returned_at: fecha ? fechaLima(fecha).toISOString() : null,
        }) });
      } catch (error) {
        errorDevolucion.textContent = error.message;
        errorDevolucion.hidden = false;
        return;
      } finally { aceptar.disabled = false; }
      modalDevolucion.close();
      mostrarAviso("Devolución registrada.");
      try { await refrescar(); }
      catch { mostrarAviso("Devolución registrada. Pulsa Actualizar para revisar el resultado.", true); }
    };
    modalDevolucion.showModal();
  }

  const filtroPrestamos = document.querySelector("#loans-filter");
  const paginaPrestamos = document.querySelector("#loans-page");
  const anteriorPrestamos = document.querySelector("#loans-prev");
  const siguientePrestamos = document.querySelector("#loans-next");
  let pagina = 1;
  let consultaPrestamos = 0;
  const limitePrestamos = 25;

  async function cargarPrestamos() {
    const consulta = ++consultaPrestamos;
    const parametros = new URLSearchParams({ page: pagina, limit: limitePrestamos });
    if (filtroPrestamos.value) parametros.set("filter_by", filtroPrestamos.value);
    const resultado = await solicitarApi(`/loans/overview?${parametros}`);
    if (consulta !== consultaPrestamos) return;
    const paginas = Math.max(1, Math.ceil(resultado.total / limitePrestamos));
    if (pagina > paginas) {
      pagina = paginas;
      return cargarPrestamos();
    }
    document.querySelector("#loans-queue").textContent =
      `${resultado.open_count} por recibir · ${cantidadTexto(resultado.overdue_count, "atrasado")}`;
    document.querySelector("#loans-pagination").hidden = paginas < 2;
    paginaPrestamos.textContent = `Página ${pagina} de ${paginas}`;
    anteriorPrestamos.disabled = pagina === 1;
    siguientePrestamos.disabled = pagina === paginas;
    const cuerpo = document.querySelector("#loans-table");
    cuerpo.replaceChildren();
    const nombres = { ACTIVO: "En préstamo", VENCIDO: "Vencido", DEVUELTO: "Devuelto", CERRADO_POR_PERDIDA: "Cerrado por pérdida" };
    for (const prestamo of resultado.loans) {
      const valores = [prestamo.unit_code];
      if (esAdministrador()) valores.push(prestamo.applicant_name, prestamo.administrator_name, prestamo.origin_reservation_id);
      valores.push(mostrarFechaLima(prestamo.starts_at), mostrarFechaLima(prestamo.due_at), nombres[prestamo.state] || prestamo.state);
      if (esAdministrador()) valores.push(`${prestamo.late_minutes} min`);
      const elemento = agregarFila(cuerpo, valores);
      const acciones = agregarCelda(elemento, "");
      if (esAdministrador() && ["ACTIVO", "VENCIDO"].includes(prestamo.state)) {
        acciones.append(boton("Devolver", () => abrirDevolucion(prestamo)));
      }
      if (esAdministrador()) acciones.append(boton("Registrar sanción", () => abrirSancion(prestamo)));
      acciones.append(boton("Detalle", () => mostrarDetalle(`Préstamo de ${prestamo.unit_code}`, [
        `Solicitante: ${prestamo.applicant_name}.`,
        `Condición al entregar: ${prestamo.delivered_condition}.`,
        `Accesorios entregados: ${prestamo.delivered_accessories.join(", ") || "Ninguno"}.`,
        `Devolución: ${mostrarFechaLima(prestamo.returned_at)}. Condición: ${prestamo.returned_condition || "Pendiente"}.`,
        `Política conservada: ${prestamo.applied_policy.name || "Sin nombre"}, versión ${prestamo.applied_policy.version || "histórica"}.`,
        `Duración autorizada: ${prestamo.applied_policy.max_duration} días. Máximo simultáneo: ${prestamo.applied_policy.max_units}.`,
      ])));
    }
    document.querySelector("#loans-empty").hidden = resultado.loans.length > 0;
  }

  function cambiarPaginaPrestamos(nuevaPagina) {
    pagina = nuevaPagina;
    anteriorPrestamos.disabled = true;
    siguientePrestamos.disabled = true;
    cargarPrestamos().catch((error) => mostrarAviso(error.message, true));
  }
  filtroPrestamos.addEventListener("change", () => cambiarPaginaPrestamos(1));
  anteriorPrestamos.addEventListener("click", () => cambiarPaginaPrestamos(pagina - 1));
  siguientePrestamos.addEventListener("click", () => cambiarPaginaPrestamos(pagina + 1));

  function seleccionarReserva(identificador) {
    const control = formularioPrestamo.elements.reservation_id;
    control.value = identificador;
    if (!control.value) throw new Error("Esta reserva ya no se puede entregar");
    actualizarVencimiento();
    control.focus();
  }

  function limpiar() {
    pagina = 1;
    consultaPrestamos++;
    formularioPrestamo.reset();
    actualizarReservas([]);
    filtroPrestamos.value = "";
  }

  return { cargar: cargarPrestamos, cargarEntregas, seleccionarReserva, limpiar };
}
