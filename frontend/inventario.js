import { leerAccesorios, mostrarErrorFormulario } from "./formularios.js?v=17";
import {
  agregarCelda, botonAccion, llenarSelector, mostrarAviso, mostrarEstado, textoRecortado, mostrarFechaLima, pedirConfirmacion,
} from "./interfaz.js?v=17";

export function crearInventario({ solicitarApi, enviarFormularioJson, esAdministrador, puedeSolicitar, abrirReserva, abrirSeguimiento }) {
  async function cargarInventario() {
    const administrar = esAdministrador();
    const [tipos, categorias, fichasSinUnidad] = await Promise.all([
      solicitarApi("/inventory/types"),
      administrar ? solicitarApi("/inventory/categories") : [],
      administrar ? solicitarApi("/inventory/items?without_unit=true") : [],
    ]);
    await buscarUnidades(tipos);
    if (!administrar) return;
    const activos = tipos.filter((tipo) => tipo.active);
    mostrarTipos(activos);
    const tiposActivos = new Map(activos.map((tipo) => [tipo.id, tipo.name]));
    const categoriasActivas = categorias.filter((categoria) => categoria.active && tiposActivos.has(categoria.item_type_id));
    const alta = document.querySelector("#inventory-quick");
    llenarSelector(alta.elements.category_id, categoriasActivas, (categoria) => `${tiposActivos.get(categoria.item_type_id)} · ${categoria.name}`, "Selecciona categoría");
    alta.querySelector('button[type="submit"]').disabled = categoriasActivas.length === 0;
    document.querySelector("#inventory-category-help").hidden = categoriasActivas.length > 0;
    const clasificacion = document.querySelector("#category-form");
    llenarSelector(clasificacion.elements.item_type_id, activos, (tipo) => tipo.name, "Selecciona tipo");
    clasificacion.querySelector('button[type="submit"]').disabled = tiposActivos.size === 0;
    document.querySelector("#complete-card").hidden = fichasSinUnidad.length === 0;
    llenarSelector(document.querySelector('#unit-form [name="item_card_id"]'), fichasSinUnidad, (ficha) => {
      const categoria = categorias.find((entrada) => entrada.id === ficha.category_id);
      const tipo = tiposActivos.get(ficha.item_type_id);
      return [ficha.name, tipo, categoria?.name].filter(Boolean).join(" · ");
    }, "Selecciona ficha sin unidad");
  }

  async function buscarUnidades(tipos) {
    const campo = document.querySelector("#inventory-search");
    const texto = campo.value.trim();
    const consulta = new URLSearchParams({ active_only: "true" });
    if (texto) consulta.set("search", texto);
    const unidades = await solicitarApi(`/inventory/units?${consulta}`);
    if (campo.value.trim() === texto) mostrarUnidades(unidades, tipos);
  }

  const dialogoTipo = document.querySelector("#type-editor");
  const editarTipo = document.querySelector("#type-edit-form");
  const mensajeTipo = document.querySelector("#type-edit-message");
  let tipoEditado = null;

  function mostrarTipos(tipos) {
    const cuerpo = document.querySelector("#types-table");
    cuerpo.replaceChildren();
    for (const tipo of tipos) {
      const fila = document.createElement("tr");
      agregarCelda(fila, tipo.name);
      agregarCelda(fila, tipo.lendable ? "Sí" : "No");
      agregarCelda(fila, "").append(botonAccion("Editar", () => {
        tipoEditado = tipo.id;
        editarTipo.reset();
        editarTipo.elements.namedItem("name").value = tipo.name;
        editarTipo.elements.lendable.checked = tipo.lendable;
        mensajeTipo.hidden = true;
        dialogoTipo.showModal();
      }));
      cuerpo.append(fila);
    }
    document.querySelector("#types-empty").hidden = tipos.length > 0;
  }

  editarTipo.addEventListener("submit", async (evento) => {
    evento.preventDefault();
    const boton = evento.submitter;
    if (boton.disabled || !tipoEditado) return;
    boton.disabled = true;
    mensajeTipo.hidden = true;
    try {
      await solicitarApi(`/inventory/types/${tipoEditado}`, {
        method: "PATCH", body: JSON.stringify(datosTipo(new FormData(editarTipo))),
      });
      dialogoTipo.close();
    } catch (error) {
      mostrarErrorFormulario(editarTipo, mensajeTipo, error);
      return;
    } finally {
      boton.disabled = false;
    }
    try {
      await cargarInventario();
      mostrarAviso("Tipo guardado.");
    } catch {
      mostrarAviso("Tipo guardado. Pulsa Actualizar.", true);
    }
  });

  document.querySelector("#inventory-filter").addEventListener("submit", (evento) => {
    evento.preventDefault();
    solicitarApi("/inventory/types")
      .then(buscarUnidades)
      .catch((error) => mostrarAviso(error.message, true));
  });

  function mostrarUnidades(unidades, tipos) {
    const cuerpo = document.querySelector("#units-table");
    cuerpo.replaceChildren();
    for (const ejemplar of unidades) {
      const fila = document.createElement("tr");
      agregarCelda(fila, ejemplar.inventory_code);
      const tipo = tipos.find((entrada) => entrada.id === ejemplar.item_type_id);
      agregarCelda(fila, ejemplar.item_name).title = tipo?.name || "";
      agregarCelda(fila, ejemplar.location);
      agregarCelda(fila, ejemplar.condition);
      mostrarEstado(agregarCelda(fila, ""), ejemplar.state);
      if (esAdministrador()) {
        agregarCelda(fila, ejemplar.serial_number);
        agregarCelda(fila, mostrarFechaLima(ejemplar.acquisition_date));
      }
      if (esAdministrador() || puedeSolicitar()) {
        const acciones = agregarCelda(fila, "");
        if (puedeSolicitar() && tipo?.active && tipo.lendable && ejemplar.state === "DISPONIBLE") {
          acciones.append(botonAccion("Reservar", () => {
            abrirReserva(ejemplar);
          }));
        }
        if (esAdministrador()) {
          acciones.append(botonAccion("Seguimiento", () => abrirSeguimiento(ejemplar)));
          acciones.append(botonAccion("Registrar otro ejemplar", () => repetirBien(ejemplar)));
          if (["DISPONIBLE", "MANTENIMIENTO"].includes(ejemplar.state)) {
            acciones.append(botonAccion("Cambiar estado", () => editarUnidad(ejemplar)));
          }
        }
      }
      cuerpo.append(fila);
    }
    document.querySelector("#units-empty").hidden = unidades.length > 0;
  }

  function datosUnidad(datos) {
    const campos = {};
    for (const clave of ["inventory_code", "location", "serial_number", "custody", "condition", "acquisition_date"]) {
      const valor = datos.get(clave)?.trim();
      if (valor) campos[clave] = valor;
    }
    const accesorios = datos.get("accessories");
    if (accesorios) campos.accessories = leerAccesorios(accesorios);
    return campos;
  }

  const alta = document.querySelector("#inventory-quick");
  function repetirBien(ejemplar) {
    alta.reset();
    alta.elements.name.value = ejemplar.item_name;
    alta.elements.category_id.value = ejemplar.category_id;
    alta.elements.location.value = ejemplar.location;
    alta.elements.inventory_code.focus();
    alta.scrollIntoView({ block: "nearest" });
  }
  alta.addEventListener("submit", (evento) => {
    evento.preventDefault();
    enviarFormularioJson(alta, "/inventory/register", (datos) => {
      const valor = (clave) => String(datos.get(clave) || "").trim();
      return {
        item: { category_id: datos.get("category_id"), name: valor("name"), description: valor("description") || null },
        unit: datosUnidad(datos),
      };
    }, "Bien registrado.", cargarInventario);
  });

  const fichaExistente = document.querySelector("#unit-form");
  fichaExistente.addEventListener("submit", (evento) => {
    evento.preventDefault();
    enviarFormularioJson(fichaExistente, "/inventory/units", (datos) => ({
      item_card_id: datos.get("item_card_id"), ...datosUnidad(datos),
    }), "Unidad registrada.", cargarInventario);
  });

  const dialogoUnidad = document.querySelector("#unit-editor");
  const estado = document.querySelector("#unit-state-form");
  let unidad = null;
  function editarUnidad(ejemplar) {
    unidad = ejemplar;
    estado.reset();
    estado.elements.state.value = ejemplar.state;
    dialogoUnidad.querySelector("h2").textContent = `Estado de ${ejemplar.inventory_code}`;
    document.querySelector("#unit-state-message").textContent = "";
    dialogoUnidad.showModal();
  }
  estado.addEventListener("submit", async (evento) => {
    evento.preventDefault();
    const boton = estado.querySelector('[type="submit"]');
    if (boton.disabled) return;
    boton.disabled = true;
    try {
      if (estado.elements.state.value === "BAJA" && !await pedirConfirmacion(
        "Dar de baja el ejemplar",
        "El ejemplar saldrá del inventario disponible. Confirma para aplicar el cambio.",
        "Dar de baja",
      )) return;
      await solicitarApi(`/inventory/units/${unidad.id}/state`, {
        method: "PATCH", body: JSON.stringify(Object.fromEntries(new FormData(estado))),
      });
      dialogoUnidad.close();
      await cargarInventario();
      mostrarAviso("Estado actualizado.");
    } catch (error) {
      mostrarErrorFormulario(estado, document.querySelector("#unit-state-message"), error);
    } finally { boton.disabled = false; }
  });

  document.querySelector("#category-form").addEventListener("submit", (evento) => {
    evento.preventDefault();
    const formulario = evento.currentTarget;
    enviarFormularioJson(formulario, "/inventory/categories", (datos) => ({ item_type_id: datos.get("item_type_id"), name: textoRecortado(datos, "name"), description: textoRecortado(datos, "description") || null }), "Categoría creada.", cargarInventario);
  });
  document.querySelector("#type-form").addEventListener("submit", (evento) => {
    evento.preventDefault();
    const formulario = evento.currentTarget;
    enviarFormularioJson(formulario, "/inventory/types", datosTipo, "Tipo de bien creado.", cargarInventario);
  });
  function datosTipo(datos) {
    return { name: textoRecortado(datos, "name"), lendable: datos.get("lendable") === "on" };
  }
  function limpiar() {
    for (const formulario of document.querySelectorAll("#inventory-view form")) formulario.reset();
    unidad = null;
    tipoEditado = null;
  }

  return { cargar: cargarInventario, limpiar };
}
