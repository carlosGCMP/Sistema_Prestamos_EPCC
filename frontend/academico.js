import { agregarFila, mostrarFechaLima, fechaLocal, llenarSelector, mostrarAviso } from "./interfaz.js?v=14";

export function crearAcademico({ solicitarApi, enviarFormularioJson, esAdministrador }) {
  const formularioPeriodo = document.querySelector("#academic-period-form");
  formularioPeriodo.addEventListener("submit", (evento) => {
    evento.preventDefault();
    enviarFormularioJson(formularioPeriodo, "/academic/terms", (datos) => {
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
  const estadoMatricula = document.querySelector("#academic-enrollment-state");
  const avisoSituacion = document.querySelector("#academic-status-period");
  let periodosAcademicos = [];
  let resumenAcademico = null;
  let matriculasPorPeriodo = new Set();
  let historialCargado = false;
  let consultaAcademica = 0;
  let guardandoAcademico = false;

  function esPeriodoAnterior() {
    const elegido = periodosAcademicos.find((fila) => fila.id_semestre === periodo.value);
    const guardado = periodosAcademicos.find((fila) => fila.nombre_semestre === resumenAcademico?.periodo);
    return Boolean(elegido && guardado && elegido.fecha_inicio < guardado.fecha_inicio);
  }

  function actualizarAccionesAcademicas() {
    const existeMatricula = matriculasPorPeriodo.has(periodo.value);
    const anterior = esPeriodoAnterior();
    estadoMatricula.textContent = estudiante.value && periodo.value && existeMatricula
      ? "Este estudiante ya tiene matrícula en el período seleccionado." : "";
    avisoSituacion.textContent = anterior
      ? `La situación actual corresponde a ${resumenAcademico.periodo}. Selecciona ese período o uno posterior para actualizarla.` : "";
    for (const boton of formularioEstudiante.querySelectorAll('button[type="submit"]')) {
      boton.disabled = guardandoAcademico || !historialCargado || !estudiante.value || !periodo.value ||
        (boton.value === "matricula" ? existeMatricula : anterior);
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
    matriculasPorPeriodo = new Set();
    historialCargado = false;
    mostrarSituacion();
    if (!persona) return;
    const parametros = new URLSearchParams({ person_id: persona });
    const [registros, matriculas] = await Promise.all([
      solicitarApi(`/academic/records?${parametros}`),
      solicitarApi(`/academic/enrollments?${parametros}`),
    ]);
    if (consulta !== consultaAcademica) return;

    resumenAcademico = registros[0] || null;
    matriculasPorPeriodo = new Set(matriculas.map((matricula) => matricula.id_semestre));
    historialCargado = true;
    const estado = document.querySelector("#academic-current-status");
    const etiqueta = [...situacion.options].find((opcion) => opcion.value === resumenAcademico?.situacion);
    estado.textContent = resumenAcademico
      ? `Última situación registrada · ${etiqueta?.text || resumenAcademico.situacion} · ${resumenAcademico.periodo}`
      : "Sin situación académica registrada.";
    const tabla = document.querySelector("#academic-matriculas-table");
    tabla.replaceChildren();
    for (const matricula of matriculas) agregarFila(tabla, [matricula.nombre_semestre, mostrarFechaLima(matricula.fecha_matricula)]);
    document.querySelector("#academic-matriculas-empty").hidden = matriculas.length > 0;
    historial.hidden = false;
    mostrarSituacion();
  }

  async function cargarAcademico() {
    if (!esAdministrador()) return;
    const [estudiantes, periodos] = await Promise.all([solicitarApi("/academic/students"), solicitarApi("/academic/terms")]);
    periodosAcademicos = periodos;
    llenarSelector(estudiante, estudiantes, (persona) => `${persona.name} · ${persona.cui || persona.id}`, "Selecciona estudiante");
    llenarSelector(periodo, periodos.map((fila) => ({ ...fila, id: fila.id_semestre })),
      (fila) => fila.nombre_semestre, "Selecciona período");
    const hoy = fechaLocal(new Date()).slice(0, 10);
    const vigente = periodos.find((fila) => fila.fecha_inicio <= hoy && hoy <= fila.fecha_fin);
    if (!periodo.value) periodo.value = vigente?.id_semestre || (periodos.length === 1 ? periodos[0].id_semestre : "");
    mensaje.textContent = !periodos.length ? "Crea un período académico para registrar una matrícula." : "";
    const tabla = document.querySelector("#academic-periods-table");
    tabla.replaceChildren();
    for (const filaPeriodo of periodos) {
      agregarFila(tabla, [filaPeriodo.nombre_semestre, filaPeriodo.fecha_inicio, filaPeriodo.fecha_fin]);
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
    if (!historialCargado || (esSituacion ? esPeriodoAnterior() : matriculasPorPeriodo.has(periodo.value))) return;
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
      await solicitarApi(esSituacion ? "/academic/records" : "/academic/enrollments", {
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

  function limpiar() {
    consultaAcademica++;
    resumenAcademico = null;
    matriculasPorPeriodo.clear();
    historialCargado = false;
    historial.hidden = true;
    formularioEstudiante.reset();
  }

  return { cargar: cargarAcademico, limpiar };
}
