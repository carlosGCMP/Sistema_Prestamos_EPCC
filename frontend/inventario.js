import { addBadge, botonAccion, fillSelect, makeCell, requiredText, showToast } from "./ui.js?v=7";

export function crearInventario({ request, submitJsonForm, isAdmin, puedeSolicitar, abrirReserva, abrirSeguimiento }) {
  async function loadInventory() {
    const administrar = isAdmin();
    const [types, categories, freeCards] = await Promise.all([
      request("/inventory/types"),
      administrar ? request("/inventory/categories") : [],
      administrar ? request("/inventory/items?without_unit=true") : [],
    ]);
    await buscarUnidades(types);
    if (!administrar) return;
    const tiposActivos = new Map(types.filter((tipo) => tipo.active).map((tipo) => [tipo.id, tipo.name]));
    const categoriasActivas = categories.filter((categoria) => categoria.active && tiposActivos.has(categoria.item_type_id));
    const alta = document.querySelector("#inventory-quick");
    fillSelect(alta.elements.category_id, categoriasActivas, (categoria) => `${tiposActivos.get(categoria.item_type_id)} · ${categoria.name}`, "Selecciona categoría");
    alta.querySelector('button[type="submit"]').disabled = categoriasActivas.length === 0;
    document.querySelector("#inventory-category-help").hidden = categoriasActivas.length > 0;
    const clasificacion = document.querySelector("#category-form");
    fillSelect(clasificacion.elements.item_type_id, types.filter((tipo) => tipo.active), (tipo) => tipo.name, "Selecciona tipo");
    clasificacion.querySelector('button[type="submit"]').disabled = tiposActivos.size === 0;
    document.querySelector("#complete-card").hidden = freeCards.length === 0;
    fillSelect(document.querySelector('#unit-form [name="item_card_id"]'), freeCards, (ficha) => {
      const categoria = categories.find((entrada) => entrada.id === ficha.category_id);
      const tipo = tiposActivos.get(ficha.item_type_id);
      return [ficha.name, tipo, categoria?.name].filter(Boolean).join(" · ");
    }, "Selecciona ficha sin unidad");
  }

  async function buscarUnidades(types) {
    const campo = document.querySelector("#inventory-search");
    const texto = campo.value.trim();
    const consulta = texto ? "?search=" + encodeURIComponent(texto) : "";
    const unidades = await request("/inventory/units" + consulta);
    if (campo.value.trim() === texto) renderUnits(unidades, types);
  }

  document.querySelector("#inventory-filter").addEventListener("submit", (evento) => {
    evento.preventDefault();
    request("/inventory/types")
      .then(buscarUnidades)
      .catch((error) => showToast(error.message, true));
  });

  function renderUnits(units, types) {
    const body = document.querySelector("#units-table");
    body.replaceChildren();
    for (const unit of units) {
      const row = document.createElement("tr");
      makeCell(row, unit.inventory_code);
      const tipo = types.find((entry) => entry.id === unit.item_type_id);
      makeCell(row, unit.item_name).title = tipo?.name || "";
      makeCell(row, unit.location);
      makeCell(row, unit.condition);
      addBadge(makeCell(row, ""), unit.state);
      if (isAdmin()) {
        makeCell(row, unit.serial_number);
        makeCell(row, unit.acquisition_date);
      }
      if (isAdmin() || puedeSolicitar()) {
        const acciones = makeCell(row, "");
        if (puedeSolicitar() && tipo?.active && tipo.lendable && unit.state === "DISPONIBLE") {
          acciones.append(botonAccion("Reservar", () => {
            abrirReserva(unit);
          }));
        }
        if (isAdmin()) {
          acciones.append(botonAccion("Seguimiento", () => abrirSeguimiento(unit)));
          acciones.append(botonAccion("Registrar otro ejemplar", () => repetirBien(unit)));
          if (["DISPONIBLE", "MANTENIMIENTO"].includes(unit.state)) {
            acciones.append(botonAccion("Cambiar estado", () => editarUnidad(unit)));
          }
        }
      }
      body.append(row);
    }
    document.querySelector("#units-empty").hidden = units.length > 0;
  }

  function datosUnidad(data) {
    const campos = {};
    for (const clave of ["inventory_code", "location", "serial_number", "custody", "condition", "acquisition_date"]) {
      const valor = data.get(clave)?.trim();
      if (valor) campos[clave] = valor;
    }
    const accesorios = data.get("accessories");
    if (accesorios) campos.accessories = accesorios.split(",").map((item) => item.trim()).filter(Boolean);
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
    submitJsonForm(alta, "/inventory/register", (data) => {
      const valor = (key) => String(data.get(key) || "").trim();
      return {
        item: { category_id: data.get("category_id"), name: valor("name"), description: valor("description") || null },
        unit: datosUnidad(data),
      };
    }, "Bien registrado.", loadInventory);
  });

  const fichaExistente = document.querySelector("#unit-form");
  fichaExistente.addEventListener("submit", (evento) => {
    evento.preventDefault();
    submitJsonForm(fichaExistente, "/inventory/units", (data) => ({
      item_card_id: data.get("item_card_id"), ...datosUnidad(data),
    }), "Unidad registrada.", loadInventory);
  });

  const dialogoUnidad = document.querySelector("#unit-editor");
  const estado = document.querySelector("#unit-state-form");
  let unidad = null;
  function editarUnidad(unit) {
    unidad = unit;
    estado.reset();
    estado.elements.state.value = unit.state;
    dialogoUnidad.querySelector("h2").textContent = `Estado de ${unit.inventory_code}`;
    document.querySelector("#unit-state-message").textContent = "";
    dialogoUnidad.showModal();
  }
  estado.addEventListener("submit", async (evento) => {
    evento.preventDefault();
    const boton = estado.querySelector('[type="submit"]');
    boton.disabled = true;
    try {
      await request(`/inventory/units/${unidad.id}/state`, {
        method: "PATCH", body: JSON.stringify(Object.fromEntries(new FormData(estado))),
      });
      dialogoUnidad.close();
      await loadInventory();
      showToast("Estado actualizado.");
    } catch (error) {
      document.querySelector("#unit-state-message").textContent = error.message;
    } finally { boton.disabled = false; }
  });

  document.querySelector("#category-form").addEventListener("submit", (event) => {
    event.preventDefault();
    const form = event.currentTarget;
    submitJsonForm(form, "/inventory/categories", (data) => ({ item_type_id: data.get("item_type_id"), name: requiredText(data, "name"), description: requiredText(data, "description") || null }), "Categoría creada.", loadInventory);
  });
  document.querySelector("#type-form").addEventListener("submit", (event) => {
    event.preventDefault();
    const form = event.currentTarget;
    submitJsonForm(form, "/inventory/types", (data) => ({ name: requiredText(data, "name"), lendable: data.get("lendable") === "on" }), "Tipo de bien creado.", loadInventory);
  });
  function limpiar() {
    for (const formulario of document.querySelectorAll("#inventory-view form")) formulario.reset();
    unidad = null;
  }

  return { cargar: loadInventory, limpiar };
}
