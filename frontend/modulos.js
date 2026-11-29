import { fechaLima } from "./consolidacion.js?v=3";

// Pantallas de políticas, préstamos y datos académicos. Sin bibliotecas externas.
export function crearModulos({ request, showToast, submitJsonForm, fillSelect,
  makeCell, dateLabel, isAdmin, refrescar, abrirSancion }) {
  let politicas = [];
  let reservas = [];

  function boton(texto, accion) {
    const elemento = document.createElement("button");
    elemento.type = "button";
    elemento.className = "button small secondary";
    elemento.textContent = texto;
    elemento.addEventListener("click", () => Promise.resolve().then(accion).catch((error) => showToast(error.message, true)));
    return elemento;
  }

  function fila(cuerpo, valores) {
    const elemento = document.createElement("tr");
    valores.forEach((valor) => makeCell(elemento, valor));
    cuerpo.append(elemento);
    return elemento;
  }

  function fechaLocal(valor) {
    return new Intl.DateTimeFormat("sv-SE", { timeZone: "America/Lima", dateStyle: "short", timeStyle: "short" }).format(new Date(valor)).replace(" ", "T");
  }

  function detalle(titulo, lineas) {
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

  function actualizarReservas(filas) {
    reservas = filas;
    const momento = Date.now();
    const vigentes = filas.filter((reserva) => reserva.state === "CONFIRMADA" &&
      new Date(reserva.starts_at).getTime() <= momento && momento < new Date(reserva.ends_at).getTime());
    fillSelect(document.querySelector('#loan-form [name="reservation_id"]'), vigentes,
      (reserva) => `Reserva ${reserva.id} · ${reserva.unit_code} · ${reserva.unit_name} · vence ${dateLabel(reserva.ends_at)}`,
      "Selecciona una reserva confirmada en horario vigente");
    altaPrestamo.disabled = vigentes.length === 0;
  }

  const formularioPrestamo = document.querySelector("#loan-form");
  const altaPrestamo = formularioPrestamo.querySelector('button[type="submit"]');
  formularioPrestamo.elements.reservation_id.addEventListener("change", () => {
    const reserva = reservas.find((elemento) => elemento.id === formularioPrestamo.elements.reservation_id.value);
    if (!reserva) {
      formularioPrestamo.elements.due_date.value = "";
      formularioPrestamo.elements.due_date.removeAttribute("max");
      return;
    }
    formularioPrestamo.elements.due_date.value = fechaLocal(reserva.ends_at);
    formularioPrestamo.elements.due_date.max = fechaLocal(reserva.ends_at);
  });
  formularioPrestamo.addEventListener("submit", async (evento) => {
    evento.preventDefault();
    if (altaPrestamo.disabled) return;
    await submitJsonForm(formularioPrestamo, "/loans", (datos) => ({
      origin_reservation_id: datos.get("reservation_id"),
      due_at: fechaLima(datos.get("due_date")).toISOString(),
      use_mode: datos.get("modalidad_uso"),
      delivered_condition: String(datos.get("condicion_entrega")).trim(),
      delivered_accessories: String(datos.get("accesorios_entregados")).split(",").map((valor) => valor.trim()).filter(Boolean),
      notes: String(datos.get("notes")).trim() || null,
    }), "Préstamo entregado.", refrescar);
    altaPrestamo.disabled = formularioPrestamo.elements.reservation_id.disabled;
  });

  const modalDevolucion = document.querySelector("#modal-devolver");
  const formularioDevolucion = document.querySelector("#return-form");
  const errorDevolucion = document.querySelector("#return-error");

  function abrirDevolucion(prestamo) {
    formularioDevolucion.reset();
    document.querySelector("#return-accessories").textContent =
      `Accesorios entregados: ${prestamo.delivered_accessories.join(", ") || "Ninguno"}`;
    errorDevolucion.textContent = "";
    errorDevolucion.hidden = true;
    formularioDevolucion.onsubmit = async (evento) => {
      evento.preventDefault();
      const datos = new FormData(formularioDevolucion);
      const aceptar = evento.submitter || formularioDevolucion.querySelector('[type="submit"]');
      if (aceptar.disabled) return;
      aceptar.disabled = true;
      errorDevolucion.hidden = true;
      try {
        const condition = datos.get("condition").trim();
        if (condition.length < 2) throw new Error("Indica la condición del bien con al menos dos caracteres.");
        const fecha = datos.get("returned_at");
        await request(`/loans/${prestamo.id}/return`, { method: "POST", body: JSON.stringify({
          condition,
          accessories: datos.get("accessories").split(",").map((valor) => valor.trim()).filter(Boolean),
          disposition: datos.get("disposition"),
          returned_at: fecha ? fechaLima(fecha).toISOString() : null,
        }) });
      } catch (error) {
        errorDevolucion.textContent = error.message;
        errorDevolucion.hidden = false;
        return;
      } finally { aceptar.disabled = false; }
      modalDevolucion.close();
      showToast("Devolución registrada.");
      try { await refrescar(); }
      catch { showToast("Devolución registrada. Pulsa Actualizar para revisar el resultado.", true); }
    };
    modalDevolucion.showModal();
  }

  async function cargarPrestamos() {
    const todos = await request("/loans");
    const filtro = document.querySelector("#loans-filter").value;
    const abiertos = todos.filter((p) => ["ACTIVO", "VENCIDO"].includes(p.state));
    const prestamos = todos.filter((p) => !filtro || (filtro === "ABIERTOS" ? abiertos.includes(p) : p.state === filtro));
    document.querySelector("#loans-queue").textContent = `${abiertos.length} por recibir · ${abiertos.filter((p) => p.state === "VENCIDO").length} atrasados`;
    const cuerpo = document.querySelector("#loans-table");
    cuerpo.replaceChildren();
    const nombres = { ACTIVO: "En préstamo", VENCIDO: "Vencido", DEVUELTO: "Devuelto", CERRADO_POR_PERDIDA: "Cerrado por pérdida" };
    for (const prestamo of prestamos) {
      const valores = [prestamo.unit_code];
      if (isAdmin()) valores.push(prestamo.applicant_name, prestamo.administrator_name, prestamo.origin_reservation_id);
      valores.push(dateLabel(prestamo.starts_at), dateLabel(prestamo.due_at), nombres[prestamo.state] || prestamo.state);
      if (isAdmin()) valores.push(`${prestamo.late_minutes} min`);
      const elemento = fila(cuerpo, valores);
      const acciones = makeCell(elemento, "");
      if (isAdmin() && ["ACTIVO", "VENCIDO"].includes(prestamo.state)) {
        acciones.append(boton("Devolver", () => abrirDevolucion(prestamo)));
      }
      if (isAdmin()) acciones.append(boton("Registrar sanción", () => abrirSancion(prestamo)));
      acciones.append(boton("Detalle", () => detalle(`Préstamo de ${prestamo.unit_code}`, [
        `Solicitante: ${prestamo.applicant_name}.`,
        `Condición al entregar: ${prestamo.delivered_condition}.`,
        `Accesorios entregados: ${prestamo.delivered_accessories.join(", ") || "Ninguno"}.`,
        `Devolución: ${dateLabel(prestamo.returned_at)}. Condición: ${prestamo.returned_condition || "Pendiente"}.`,
        `Política conservada: ${prestamo.applied_policy.name || "Sin nombre"}, versión ${prestamo.applied_policy.version || "histórica"}.`,
        `Duración autorizada: ${prestamo.applied_policy.max_duration} días. Máximo simultáneo: ${prestamo.applied_policy.max_units}.`,
      ])));
    }
    document.querySelector("#loans-empty").hidden = prestamos.length > 0;
    actualizarReservas(reservas);
  }

  document.querySelector("#loans-filter").addEventListener("change", () => cargarPrestamos().catch((error) => showToast(error.message, true)));

  const formularioPolitica = document.querySelector("#policy-form");
  formularioPolitica.elements.role.addEventListener("change", () => {
    const maximo = formularioPolitica.elements.role.value === "ESTUDIANTE" ? 3 : 7;
    formularioPolitica.elements.max_duration.max = String(maximo);
    formularioPolitica.elements.max_duration.value = String(maximo);
  });
  formularioPolitica.addEventListener("submit", (evento) => {
    evento.preventDefault();
    submitJsonForm(formularioPolitica, "/policies", (datos) => {
      const desde = datos.get("valid_from");
      const hasta = datos.get("valid_until");
      if (desde && hasta && hasta <= desde) throw new Error("El fin de vigencia debe ser posterior al inicio.");
      const { item_type_id: tipo, role: rol } = formularioPolitica.elements;
      const nombre = String(datos.get("name")).trim() || `${tipo.selectedOptions[0].text} · ${rol.selectedOptions[0].text}`;
      return {
        name: nombre, role: datos.get("role"), item_type_id: datos.get("item_type_id"),
        max_units: Number(datos.get("max_units")), max_duration: Number(datos.get("max_duration")),
        permitted: datos.get("permitted") === "on", duration_unit: "DIAS",
        valid_from: desde ? fechaLima(desde).toISOString() : null,
        valid_until: hasta ? fechaLima(hasta).toISOString() : null,
      };
    }, "Nueva versión publicada.", async () => {
      formularioPolitica.elements.role.dispatchEvent(new Event("change"));
      await cargarPoliticas();
    });
  });

  async function cargarPoliticas() {
    const filtros = document.querySelector("#policy-filters");
    const consulta = new URLSearchParams();
    for (const [clave, valor] of new FormData(filtros)) {
      if (valor) consulta.set(clave, clave === "current" ? "true" : valor);
    }
    const [tipos, resultado] = await Promise.all([request("/inventory/types"), request(`/policies?${consulta}`)]);
    politicas = resultado;
    fillSelect(filtros.elements.item_type_id, tipos, (tipo) => tipo.name, "Todos los tipos");
    filtros.elements.item_type_id.disabled = false;
    const formularioConsulta = document.querySelector("#policy-lookup");
    fillSelect(formularioConsulta.elements.item_type_id, tipos, (tipo) => tipo.name, "Selecciona tipo");
    if (isAdmin()) {
      const personas = await request("/people?limit=500");
      fillSelect(formularioConsulta.elements.person_id, personas, (persona) => persona.full_name, "Selecciona persona");
    }
    const tiposActivos = tipos.filter((tipo) => tipo.active);
    fillSelect(formularioPolitica.elements.item_type_id, tiposActivos, (tipo) => tipo.name, "Selecciona tipo de bien");
    formularioPolitica.querySelector('button[type="submit"]').disabled = tiposActivos.length === 0;
    const cuerpo = document.querySelector("#policies-table");
    cuerpo.replaceChildren();
    for (const politica of politicas) {
      const elemento = fila(cuerpo, [
        tipos.find((tipo) => tipo.id === politica.item_type_id)?.name || politica.item_type_id,
        politica.role === "ESTUDIANTE" ? "Estudiante" : "Docente", politica.version,
        politica.max_units, politica.max_duration, politica.permitted ? "Permitido" : "No permitido",
        `${dateLabel(politica.valid_from)} → ${dateLabel(politica.valid_until)}`,
        politica.status === "VIGENTE" ? "Vigente" : politica.status === "PROGRAMADA" ? "Programada" : "Finalizada",
      ]);
      if (isAdmin()) {
        const acciones = makeCell(elemento, "");
        acciones.append(boton("Nueva versión", () => {
          for (const campo of ["name", "role", "item_type_id", "max_units", "max_duration"]) formularioPolitica.elements[campo].value = politica[campo];
          formularioPolitica.elements.permitted.checked = politica.permitted;
          formularioPolitica.elements.valid_from.value = "";
          formularioPolitica.elements.valid_until.value = "";
          formularioPolitica.elements.max_duration.max = politica.role === "ESTUDIANTE" ? "3" : "7";
          formularioPolitica.scrollIntoView({ behavior: "smooth" });
        }));
        acciones.append(boton("Ver versión", async () => {
          const historial = await request(`/policies/${politica.id}/history`);
          detalle(`Historial: ${politica.name}`, historial.map((texto) => {
            const version = JSON.parse(texto);
            return `Versión ${version.version}: ${version.max_duration} días, ${version.max_units} bienes simultáneos; ${version.permitted ? "reservas permitidas" : "reservas no permitidas"}. Publicada para ${version.role}.`;
          }));
        }));
      }
    }
    document.querySelector("#policies-empty").hidden = politicas.length > 0;
  }

  document.querySelector("#policy-filters").addEventListener("submit", (evento) => {
    evento.preventDefault();
    cargarPoliticas().catch((error) => showToast(error.message, true));
  });
  document.querySelector("#policy-lookup").addEventListener("submit", async (evento) => {
    evento.preventDefault();
    const resultado = document.querySelector("#policy-result");
    const datos = new FormData(evento.currentTarget);
    const params = new URLSearchParams({ item_type_id: datos.get("item_type_id") });
    if (isAdmin() && datos.get("person_id")) params.set("person_id", datos.get("person_id"));
    if (datos.get("starts_at")) params.set("starts_at", fechaLima(datos.get("starts_at")).toISOString());
    try {
      const regla = await request(`/policies/applicable?${params}`);
      resultado.textContent = `${regla.name} · versión ${regla.version} · ${regla.permitted ? "Permitido" : "Denegado"} · ${regla.max_units} bienes · ${regla.max_duration} días`;
    } catch (error) { resultado.textContent = error.message; }
  });

  const formularioPeriodo = document.querySelector("#academic-period-form");
  formularioPeriodo.addEventListener("submit", (evento) => {
    evento.preventDefault();
    submitJsonForm(formularioPeriodo, "/academic/terms", (datos) => {
      if (datos.get("fecha_fin") <= datos.get("fecha_inicio")) throw new Error("El fin del período debe ser posterior al inicio.");
      const nombre = datos.get("nombre_semestre").trim();
      if (nombre.length < 2) throw new Error("Indica un nombre de período de al menos dos caracteres.");
      return { ...Object.fromEntries(datos), nombre_semestre: nombre };
    }, "Período registrado.", cargarAcademico);
  });
  const formularioEstudiante = document.querySelector("#academic-student-form");
  const { persona_id: estudiante, id_semestre: periodo, situacion } = formularioEstudiante.elements;
  const mensaje = document.querySelector("#academic-form-status");
  const historial = document.querySelector("#academic-history");
  let periodosAcademicos = [];
  let resumenAcademico = null;
  let consultaAcademica = 0;
  let guardandoAcademico = false;

  function actualizarAccionesAcademicas() {
    for (const boton of formularioEstudiante.querySelectorAll('button[type="submit"]')) {
      boton.disabled = guardandoAcademico || !estudiante.value || !periodo.value;
    }
  }

  function mostrarSituacion() {
    const seleccionado = periodosAcademicos.find((fila) => fila.id_semestre === periodo.value);
    situacion.value = resumenAcademico && resumenAcademico.periodo === seleccionado?.nombre_semestre
      ? resumenAcademico.situacion : "";
    actualizarAccionesAcademicas();
  }

  async function cargarHistorialAcademico() {
    const persona = estudiante.value;
    const consulta = ++consultaAcademica;
    historial.hidden = true;
    resumenAcademico = null;
    mostrarSituacion();
    if (!persona) return;
    const parametros = new URLSearchParams({ person_id: persona });
    const [registros, matriculas] = await Promise.all([
      request(`/academic/records?${parametros}`),
      request(`/academic/enrollments?${parametros}`),
    ]);
    if (consulta !== consultaAcademica) return;

    resumenAcademico = registros[0] || null;
    const estado = document.querySelector("#academic-current-status");
    const etiqueta = [...situacion.options].find((opcion) => opcion.value === resumenAcademico?.situacion);
    estado.textContent = resumenAcademico
      ? `Última situación registrada · ${etiqueta?.text || resumenAcademico.situacion} · ${resumenAcademico.periodo}`
      : "Sin situación académica registrada.";
    const tabla = document.querySelector("#academic-matriculas-table");
    tabla.replaceChildren();
    for (const matricula of matriculas) fila(tabla, [matricula.nombre_semestre, dateLabel(matricula.fecha_matricula)]);
    document.querySelector("#academic-matriculas-empty").hidden = matriculas.length > 0;
    historial.hidden = false;
    mostrarSituacion();
  }

  async function cargarAcademico() {
    if (!isAdmin()) return;
    const [estudiantes, periodos] = await Promise.all([request("/academic/students"), request("/academic/terms")]);
    periodosAcademicos = periodos;
    fillSelect(estudiante, estudiantes, (persona) => `${persona.name} · ${persona.cui || persona.id}`, "Selecciona estudiante");
    fillSelect(periodo, periodos.map((fila) => ({ ...fila, id: fila.id_semestre })),
      (fila) => fila.nombre_semestre, "Selecciona período");
    mensaje.textContent = !periodos.length ? "Crea un período académico para registrar una matrícula." : "";
    const tabla = document.querySelector("#academic-periods-table");
    tabla.replaceChildren();
    for (const filaPeriodo of periodos) {
      fila(tabla, [filaPeriodo.nombre_semestre, filaPeriodo.fecha_inicio, filaPeriodo.fecha_fin]);
    }
    document.querySelector("#academic-periods-empty").hidden = periodos.length > 0;
    await cargarHistorialAcademico();
  }

  estudiante.addEventListener("change", () => {
    mensaje.textContent = "";
    cargarHistorialAcademico().catch((error) => { mensaje.textContent = error.message; });
  });
  periodo.addEventListener("change", () => {
    mensaje.textContent = "";
    mostrarSituacion();
  });
  formularioEstudiante.addEventListener("submit", async (evento) => {
    evento.preventDefault();
    if (guardandoAcademico || !estudiante.value || !periodo.value) return;
    const esSituacion = evento.submitter?.value === "situacion";
    if (esSituacion && !situacion.value) {
      mensaje.textContent = "Selecciona la situación que quieres registrar.";
      situacion.focus();
      return;
    }
    const datos = esSituacion
      ? { persona_id: estudiante.value, periodo: periodosAcademicos.find((fila) => fila.id_semestre === periodo.value).nombre_semestre, situacion: situacion.value }
      : { persona_id: estudiante.value, id_semestre: periodo.value };
    guardandoAcademico = true;
    actualizarAccionesAcademicas();
    mensaje.textContent = "Guardando…";
    try {
      await request(esSituacion ? "/academic/records" : "/academic/enrollments", {
        method: "POST", body: JSON.stringify(datos),
      });
      mensaje.textContent = esSituacion ? "Situación registrada." : "Matrícula registrada.";
      try { await cargarHistorialAcademico(); }
      catch { mensaje.textContent += " Pulsa Actualizar para consultar el historial."; }
    } catch (error) {
      mensaje.textContent = error.message;
    } finally {
      guardandoAcademico = false;
      actualizarAccionesAcademicas();
    }
  });

  for (const cerrar of document.querySelectorAll('[data-action="cerrar-modal"]')) {
    cerrar.addEventListener("click", () => { cerrar.closest("dialog").close(); });
  }
  return { cargarPoliticas, cargarPrestamos, cargarAcademico, actualizarReservas,
    limpiar() { politicas = []; reservas = []; consultaAcademica++; resumenAcademico = null; historial.hidden = true; } };
}
