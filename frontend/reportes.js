import { cantidadTexto, mostrarFechaLima, fechaLima, llenarSelector, agregarCelda } from "./interfaz.js?v=17";

// Reportes solo consulta datos: no crea ni modifica registros.
export function crearReportes({ solicitarApi, esAdministrador }) {
  const vista = document.querySelector("#reports-view");
  const boton = document.querySelector("#reports-refresh");
  const fecha = document.querySelector("#reports-date");
  const error = document.querySelector("#reports-error");
  const totales = vista.querySelectorAll("[data-report-total]");
  const grupos = {
    inventario_por_estado: document.querySelector("#reports-inventory"),
    reservas_por_fase: document.querySelector("#reports-reservations"),
    prestamos_por_estado: document.querySelector("#reports-loans"),
  };
  const nombres = {
    DISPONIBLE: "Disponible", PRESTADA: "Prestada", MANTENIMIENTO: "Mantenimiento",
    BAJA: "De baja", PENDIENTE: "Solicitada", CONFIRMADA: "Confirmada",
    RECHAZADA: "Rechazada", CANCELADA: "Cancelada", ATENDIDA: "Atendida",
    VENCIDA: "Vencida", ACTIVO: "Prestado", VENCIDO: "Vencido",
    POR_INICIAR: "Por iniciar", EN_CURSO: "En curso", SIN_ENTREGA: "Terminada sin entrega",
    SIN_REVISION: "Vencida sin revisión",
    DEVUELTO: "Devuelto", CERRADO_POR_PERDIDA: "Cerrado por pérdida",
  };

  function mostrarEstados(lista, estados) {
    lista.replaceChildren();
    const total = Object.values(estados).reduce((acumulado, cantidad) => acumulado + cantidad, 0);
    for (const [estado, cantidad] of Object.entries(estados)) {
      const fila = document.createElement("li");
      const nombre = document.createElement("span");
      const numero = document.createElement("strong");
      nombre.className = "reports-state";
      nombre.dataset.estado = estado;
      nombre.textContent = nombres[estado] || estado;
      numero.textContent = cantidad;
      const barra = document.createElement("span");
      barra.className = "reports-bar";
      barra.setAttribute("aria-hidden", "true");
      barra.style.setProperty("--parte", (total ? cantidad / total * 100 : 0) + "%");
      fila.dataset.estado = estado;
      fila.append(nombre, numero, barra);
      lista.append(fila);
    }
    if (!lista.children.length) {
      const mensaje = document.createElement("li");
      mensaje.className = "reports-empty";
      mensaje.textContent = "No hay registros todavía.";
      lista.append(mensaje);
    }
  }

  async function cargar() {
    if (!esAdministrador() || boton.disabled) return;
    boton.disabled = true;
    boton.textContent = "Actualizando…";
    vista.setAttribute("aria-busy", "true");
    error.hidden = true;
    try {
      const datos = await solicitarApi("/reports/summary");
      if (!esAdministrador()) return; // La sesión pudo cerrarse durante la consulta.
      totales.forEach((elemento) => {
        elemento.textContent = datos[elemento.dataset.reportTotal];
      });
      for (const [clave, lista] of Object.entries(grupos)) {
        mostrarEstados(lista, datos[clave]);
      }
      fecha.textContent = `Actualizado: ${mostrarFechaLima(datos.generado_en)}`;
    } catch (problema) {
      error.textContent = `No se pudo actualizar el resumen. ${problema.message}`;
      error.hidden = false;
    } finally {
      boton.disabled = false;
      boton.textContent = "Actualizar reportes";
      vista.setAttribute("aria-busy", "false");
    }
  }

  const filtro = document.querySelector("#tracking-form");
  const tabla = document.querySelector("#tracking-table");
  const seguimientoEstado = document.querySelector("#tracking-status");
  const buscadorUnidad = document.querySelector("#tracking-unit-search");
  const selectorUnidad = filtro.elements.unit_id;
  const busquedaEstado = document.querySelector("#tracking-unit-status");
  const anterior = document.querySelector("#tracking-prev");
  const siguiente = document.querySelector("#tracking-next");
  let pagina = 1;
  let consulta = null;
  let revisionBusqueda = 0;
  let esperaBusqueda;

  const etiquetaUnidad = (unidad) => `${unidad.item_name} · ${unidad.inventory_code}`;

  async function cargarUsuarios() {
    const personas = await solicitarApi("/people?limit=500");
    llenarSelector(filtro.elements.person_id, personas, (p) => [p.full_name, p.cui].filter(Boolean).join(" · "), "Cualquier usuario");
  }

  async function cargarEjemplares(revision) {
    const texto = buscadorUnidad.value.trim();
    const parametros = new URLSearchParams({ limit: "500" });
    if (texto) parametros.set("search", texto);
    try {
      const unidades = await solicitarApi(`/inventory/units?${parametros}`);
      if (revision !== revisionBusqueda || !esAdministrador()) return;
      const seleccion = selectorUnidad.selectedOptions[0];
      const indicacion = !texto ? "Cualquier ejemplar"
        : unidades.length ? "Selecciona un ejemplar" : "Sin coincidencias";
      llenarSelector(selectorUnidad, unidades, etiquetaUnidad, indicacion);
      // Un acceso desde Inventario puede apuntar a un ejemplar fuera de la lista inicial.
      if (seleccion?.value && !selectorUnidad.value) {
        selectorUnidad.add(seleccion);
        selectorUnidad.value = seleccion.value;
        selectorUnidad.disabled = false;
      }
      busquedaEstado.textContent = !texto ? "" : unidades.length
        ? `${cantidadTexto(unidades.length, "coincidencia")}. Selecciona un ejemplar.`
        : "No se encontraron bienes o códigos con esa búsqueda.";
    } catch (error) {
      if (revision === revisionBusqueda && esAdministrador()) busquedaEstado.textContent = error.message;
    }
  }

  async function seguimiento() {
    if (!consulta || !esAdministrador()) return;
    const solicitada = consulta;
    anterior.disabled = true;
    siguiente.disabled = true;
    seguimientoEstado.textContent = "Consultando…";
    try {
      const parametros = new URLSearchParams(consulta);
      parametros.set("page", pagina);
      const datos = await solicitarApi(`/reports/tracking?${parametros}`);
      if (!esAdministrador() || solicitada !== consulta) return;
      tabla.replaceChildren();
      for (const [operacion, filas] of [["Reserva", datos.reservas], ["Préstamo", datos.prestamos]]) {
        for (const registro of filas) {
          const fila = document.createElement("tr");
          agregarCelda(fila, operacion);
          agregarCelda(fila, registro.persona);
          const ejemplar = agregarCelda(fila, registro.objeto);
          if (registro.bien) {
            const nombre = document.createElement("strong");
            nombre.textContent = registro.bien;
            const codigo = document.createElement("small");
            codigo.className = "muted tracking-unit-code";
            codigo.textContent = registro.objeto;
            ejemplar.replaceChildren(nombre, codigo);
          }
          agregarCelda(fila, mostrarFechaLima(registro.desde));
          agregarCelda(fila, nombres[registro.estado] || registro.estado);
          tabla.append(fila);
        }
      }
      seguimientoEstado.textContent = datos.total_reservas || datos.total_prestamos
        ? `${cantidadTexto(datos.total_reservas, "reserva")} · ${cantidadTexto(datos.total_prestamos, "préstamo")} · página ${pagina}`
        : "No hay reservas ni préstamos con estos filtros.";
      anterior.disabled = pagina === 1;
      siguiente.disabled = pagina * 20 >= Math.max(datos.total_reservas, datos.total_prestamos);
    } catch (error) {
      if (!esAdministrador() || solicitada !== consulta) return;
      tabla.replaceChildren();
      seguimientoEstado.textContent = error.message;
      anterior.disabled = pagina === 1;
    }
  }

  filtro.addEventListener("submit", (evento) => {
    evento.preventDefault();
    const datos = new FormData(filtro);
    const desde = datos.get("starts_at");
    const hasta = datos.get("ends_at");
    const faltaObjetivo = !datos.get("person_id") && !datos.get("unit_id");
    if (faltaObjetivo || (desde && hasta && hasta < desde)) {
      consulta = null;
      tabla.replaceChildren();
      anterior.disabled = true;
      siguiente.disabled = true;
      seguimientoEstado.textContent = faltaObjetivo
        ? "Selecciona un usuario o un ejemplar antes de consultar."
        : "Hasta debe ser igual o posterior a Desde.";
      const campo = faltaObjetivo ? buscadorUnidad : filtro.elements.ends_at;
      campo.focus();
      return;
    }
    consulta = new URLSearchParams();
    for (const campo of ["person_id", "unit_id", "starts_at", "ends_at"]) {
      const valor = datos.get(campo);
      if (!valor) continue;
      if (campo.endsWith("_at")) {
        const fecha = fechaLima(valor);
        if (campo === "ends_at") fecha.setUTCDate(fecha.getUTCDate() + 1);
        consulta.set(campo, fecha.toISOString());
      } else {
        consulta.set(campo, valor);
      }
    }
    pagina = 1;
    seguimiento();
  });

  async function abrir(persona = null, unidad = null) {
    if (persona || unidad) limpiarSeguimiento();
    try {
      window.clearTimeout(esperaBusqueda);
      await Promise.all([cargar(), cargarUsuarios(), cargarEjemplares(++revisionBusqueda)]);
      if (!esAdministrador()) return;
      if (persona || unidad) {
        const control = persona ? filtro.elements.person_id : selectorUnidad;
        const registro = persona || unidad;
        if (![...control.options].some((opcion) => opcion.value === registro.id)) {
          control.add(new Option(persona ? persona.full_name : etiquetaUnidad(unidad), registro.id));
        }
        control.disabled = false;
        control.value = registro.id;
        filtro.requestSubmit();
        filtro.scrollIntoView({ block: "nearest" });
      }
    } catch (error) { seguimientoEstado.textContent = error.message; }
  }

  anterior.addEventListener("click", () => { pagina -= 1; seguimiento(); });
  siguiente.addEventListener("click", () => { pagina += 1; seguimiento(); });
  function invalidarSeguimiento() {
    if (!consulta) return;
    consulta = null;
    tabla.replaceChildren();
    anterior.disabled = true;
    siguiente.disabled = true;
    seguimientoEstado.textContent = "Filtros modificados. Pulsa Consultar seguimiento.";
  }

  filtro.addEventListener("change", (evento) => {
    if (evento.target !== buscadorUnidad) invalidarSeguimiento();
  });

  buscadorUnidad.addEventListener("input", () => {
    const teniaUnidad = Boolean(selectorUnidad.value);
    llenarSelector(selectorUnidad, [], etiquetaUnidad, "Buscando ejemplares…");
    if (teniaUnidad) invalidarSeguimiento();
    busquedaEstado.textContent = "Buscando ejemplares…";
    window.clearTimeout(esperaBusqueda);
    const revision = ++revisionBusqueda;
    esperaBusqueda = window.setTimeout(() => cargarEjemplares(revision), 200);
  });
  buscadorUnidad.addEventListener("keydown", (evento) => {
    if (evento.key === "Enter") evento.preventDefault();
  });

  function limpiarSeguimiento() {
    window.clearTimeout(esperaBusqueda);
    revisionBusqueda += 1;
    consulta = null;
    pagina = 1;
    filtro.reset();
    llenarSelector(selectorUnidad, [], etiquetaUnidad, "Cualquier ejemplar");
    busquedaEstado.textContent = "";
    filtro.querySelector("details").open = false;
    tabla.replaceChildren();
    seguimientoEstado.textContent = "";
    anterior.disabled = true;
    siguiente.disabled = true;
  }

  document.querySelector("#tracking-clear").addEventListener("click", () => {
    limpiarSeguimiento();
    cargarEjemplares(revisionBusqueda);
  });

  function limpiar() {
    totales.forEach((elemento) => { elemento.textContent = "—"; });
    Object.values(grupos).forEach((lista) => lista.replaceChildren());
    fecha.textContent = "Los datos se consultan al abrir esta sección.";
    error.hidden = true;
    error.textContent = "";
    limpiarSeguimiento();
  }

  boton.addEventListener("click", cargar);
  return { cargar, abrir, limpiar };
}
