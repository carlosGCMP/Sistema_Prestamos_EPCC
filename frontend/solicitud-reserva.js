import { fechaLima, llenarSelector, mostrarAviso } from "./interfaz.js?v=8";

export function crearSolicitud({ solicitarApi, actualizarListado }) {
  const formulario = document.querySelector("#reservation-form");
  const campos = formulario.elements;
  const estado = document.querySelector("#availability-status");
  const politica = document.querySelector("#availability-policy");
  const ayudaHorario = document.querySelector("#reservation-timing-help");
  const enviar = formulario.querySelector('[type="submit"]');
  const duracionPersonalizada = document.querySelector("#reservation-custom-duration");
  const hora = new Intl.DateTimeFormat("es-PE", { timeStyle: "short", timeZone: "America/Lima" });
  let bienes = [];
  let horarios = [];
  let intervalo = null;
  let preferido = null;
  let revision = 0;
  let guardando = false;
  let cargaCatalogo = 0;

  function clave(unidad) {
    return JSON.stringify([unidad.category_id, unidad.item_name.trim().toLowerCase()]);
  }

  function mostrarBienes(adicional) {
    const grupos = new Map();
    for (const unidad of bienes) grupos.set(clave(unidad), unidad);
    const elegido = adicional || bienes.find((unidad) => unidad.item_card_id === campos.item_card_id.value);
    if (elegido) grupos.set(clave(elegido), elegido);
    const opciones = [...grupos.values()].sort((a, b) => a.item_name.localeCompare(b.item_name, "es"))
      .map((unidad) => ({ ...unidad, id: unidad.item_card_id }));
    llenarSelector(campos.item_card_id, opciones,
      (unidad) => [unidad.item_name, unidad.category_name].filter(Boolean).join(" · "),
      opciones.length ? "Selecciona un bien" : "No hay bienes reservables");
    if (elegido) campos.item_card_id.value = elegido.item_card_id;
  }

  async function cargarBienes() {
    const carga = ++cargaCatalogo;
    const [unidades, tipos, categorias, horario] = await Promise.all([
      solicitarApi("/inventory/units?state=DISPONIBLE&limit=500"),
      solicitarApi("/inventory/types"),
      solicitarApi("/inventory/categories"),
      solicitarApi("/reservations/timing"),
    ]);
    if (carga !== cargaCatalogo) return;
    campos.custom_minutes.min = horario.min_duration_minutes;
    ayudaHorario.textContent = `Solicita con ${horario.min_advance_minutes} minutos de anticipación. Tiempo de uso mínimo: ${horario.min_duration_minutes} minutos.`;
    const categoriasActivas = new Map(categorias.filter((categoria) => categoria.active)
      .map((categoria) => [categoria.id, categoria.name]));
    const reservables = new Set(tipos.filter((tipo) => tipo.active && tipo.lendable).map((tipo) => tipo.id));
    const elegido = bienes.find((unidad) => unidad.item_card_id === campos.item_card_id.value);
    bienes = unidades.filter((unidad) => reservables.has(unidad.item_type_id) && categoriasActivas.has(unidad.category_id))
      .map((unidad) => ({ ...unidad, category_name: categoriasActivas.get(unidad.category_id) }));
    if (elegido && !bienes.some((unidad) => unidad.id === elegido.id)) bienes.push(elegido);
    mostrarBienes();
  }

  function ajustarCampos() {
    const modo = campos.mode.value;
    const hayBien = Boolean(campos.item_card_id.value);
    campos.mode.closest("label").hidden = !hayBien;
    for (const etiqueta of formulario.querySelectorAll("[data-reservation-mode]")) {
      etiqueta.hidden = !hayBien || etiqueta.dataset.reservationMode !== modo;
      const control = etiqueta.querySelector("input, select");
      if (control !== campos.slot) control.disabled = etiqueta.hidden;
    }
    duracionPersonalizada.hidden = !hayBien || modo !== "day" || campos.duration.value !== "custom";
    campos.custom_minutes.disabled = duracionPersonalizada.hidden;
    campos.custom_minutes.required = !duracionPersonalizada.hidden;
  }

  function actualizarEnvio() {
    enviar.disabled = guardando || !intervalo || !campos.unit_id.value;
  }

  function limpiarEjemplares() {
    intervalo = null;
    llenarSelector(campos.unit_id, [], () => "", "Elige un horario primero");
    campos.unit_id.closest("label").hidden = true;
    actualizarEnvio();
  }

  async function mostrarPolitica(bien, inicio, version) {
    const consulta = new URLSearchParams({ item_type_id: bien.item_type_id });
    if (inicio) consulta.set("starts_at", inicio);
    try {
      const regla = await solicitarApi(`/policies/applicable?${consulta}`);
      if (version !== revision) return;
      politica.textContent = regla.permitted
        ? `Para este bien, hasta ${regla.max_duration} días y ${regla.max_units} ejemplares simultáneos.`
        : "La política aplicable a tu rol no permite solicitar este bien.";
    } catch (error) {
      if (version === revision) politica.textContent = error.message;
    }
  }

  async function buscarEjemplares(bien, horario, version) {
    estado.textContent = "Consultando ejemplares…";
    const consulta = new URLSearchParams({
      item_card_id: bien.item_card_id, starts_at: horario.starts_at, ends_at: horario.ends_at,
    });
    const unidades = await solicitarApi(`/inventory/availability?${consulta}`);
    if (version !== revision) return;
    const etiqueta = (unidad) => `${unidad.inventory_code} · ${unidad.location}`;
    llenarSelector(campos.unit_id, unidades, etiqueta,
      unidades.length ? "Selecciona un ejemplar" : "Sin ejemplares disponibles");
    campos.unit_id.closest("label").hidden = unidades.length <= 1;
    const seleccion = unidades.find((unidad) => unidad.id === preferido) || (unidades.length === 1 ? unidades[0] : null);
    if (seleccion) campos.unit_id.value = seleccion.id;
    intervalo = horario;
    if (unidades.length === 1) estado.textContent = `Ejemplar disponible · ${etiqueta(unidades[0])}`;
    else if (unidades.length) estado.textContent = `${unidades.length} ejemplares disponibles para este horario.`;
    else estado.textContent = "No hay ejemplares disponibles para ese horario. Prueba con otro.";
    actualizarEnvio();
  }

  function bienActual() {
    return bienes.find((unidad) => unidad.item_card_id === campos.item_card_id.value);
  }

  async function actualizarHorario() {
    const version = ++revision;
    ajustarCampos();
    limpiarEjemplares();
    horarios = [];
    llenarSelector(campos.slot, [], () => "", "Elige el día y la duración");
    estado.textContent = "";
    politica.textContent = "";
    const bien = bienActual();
    if (!bien) return;
    const mismoDia = campos.mode.value === "day";
    const inicio = mismoDia ? campos.day.value && `${campos.day.value}T00:00` : campos.starts_at.value;
    mostrarPolitica(bien, inicio ? fechaLima(inicio).toISOString() : null, version);
    try {
      if (mismoDia) {
        if (!campos.day.value) return;
        if (!campos.custom_minutes.disabled && !campos.custom_minutes.validity.valid) {
          estado.textContent = `Indica una duración de ${campos.custom_minutes.min} a ${campos.custom_minutes.max} minutos.`;
          return;
        }
        const minutos = campos.custom_minutes.disabled ? campos.duration.value : campos.custom_minutes.value;
        const consulta = new URLSearchParams({ item_card_id: bien.item_card_id, day: campos.day.value, minutes: minutos });
        estado.textContent = "Buscando horarios…";
        const opciones = await solicitarApi(`/inventory/availability/slots?${consulta}`);
        if (version !== revision) return;
        horarios = opciones.map((opcion) => ({ ...opcion, id: opcion.starts_at }));
        llenarSelector(campos.slot, horarios, (opcion) => {
          const fin = opcion.ends_at.slice(0, 10) === campos.day.value ? "" : " (+1 día)";
          return `${hora.format(new Date(opcion.starts_at))} → ${hora.format(new Date(opcion.ends_at))}${fin}`;
        },
          horarios.length ? "Selecciona un horario" : "Sin horarios disponibles");
        estado.textContent = horarios.length ? "" : "No hay horarios para ese día y duración. Prueba otro día o una duración menor.";
        if (horarios.length === 1) {
          campos.slot.value = horarios[0].id;
          campos.slot.dispatchEvent(new Event("change"));
        }
      } else if (inicio && campos.ends_at.value) {
        await buscarEjemplares(bien, {
          starts_at: fechaLima(inicio).toISOString(), ends_at: fechaLima(campos.ends_at.value).toISOString(),
        }, version);
      }
    } catch (error) {
      if (version === revision) estado.textContent = error.message;
    }
  }

  campos.slot.addEventListener("change", async () => {
    const version = ++revision;
    limpiarEjemplares();
    estado.textContent = "";
    const bien = bienActual();
    const horario = horarios.find((opcion) => opcion.id === campos.slot.value);
    if (!bien || !horario) return;
    mostrarPolitica(bien, horario.starts_at, version);
    try { await buscarEjemplares(bien, horario, version); }
    catch (error) { if (version === revision) estado.textContent = error.message; }
  });
  campos.item_card_id.addEventListener("change", () => { preferido = null; actualizarHorario(); });
  for (const nombre of ["mode", "day", "duration", "starts_at", "ends_at"]) {
    campos[nombre].addEventListener("change", actualizarHorario);
  }
  campos.custom_minutes.addEventListener("input", actualizarHorario);
  campos.unit_id.addEventListener("change", actualizarEnvio);

  formulario.addEventListener("submit", async (evento) => {
    evento.preventDefault();
    if (enviar.disabled) return;
    const uso = campos.intended_use.value.trim();
    if (uso.length < 3) {
      estado.textContent = "Indica para qué usarás el bien (mínimo 3 caracteres).";
      campos.intended_use.focus();
      return;
    }
    guardando = true;
    actualizarEnvio();
    try {
      await solicitarApi("/reservations", { method: "POST", body: JSON.stringify({
        starts_at: intervalo.starts_at, ends_at: intervalo.ends_at,
        unit_id: campos.unit_id.value, intended_use: uso,
      }) });
      limpiar();
      mostrarAviso("Solicitud enviada. Queda pendiente de confirmación.");
      try { await Promise.all([cargarBienes(), actualizarListado()]); }
      catch { estado.textContent = "Solicitud enviada. Pulsa Actualizar para recargar la vista."; }
    } catch (error) {
      estado.textContent = error.message;
    } finally {
      guardando = false;
      actualizarEnvio();
    }
  });

  function limpiar() {
    cargaCatalogo++;
    formulario.reset();
    bienes = [];
    preferido = null;
    ayudaHorario.textContent = "";
    mostrarBienes();
    actualizarHorario();
  }

  function elegirBien(unidad, uso = "") {
    preferido = unidad.id;
    if (!bienes.some((bien) => bien.id === unidad.id)) bienes.push(unidad);
    mostrarBienes(unidad);
    if (uso) campos.intended_use.value = uso;
    actualizarHorario();
    (campos.mode.value === "day" ? campos.day : campos.starts_at).focus();
    formulario.scrollIntoView({ block: "nearest" });
  }

  limpiar();
  return { cargarBienes, elegirBien, limpiar };
}
