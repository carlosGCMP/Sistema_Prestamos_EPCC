export function fechaLima(valor) {
  return new Date(valor.length === 10 ? valor + "T00:00:00-05:00" : valor + "-05:00");
}

export function botonAccion(texto, accion) {
  const boton = document.createElement("button");
  boton.type = "button";
  boton.className = "button small secondary";
  boton.textContent = texto;
  boton.addEventListener("click", accion);
  return boton;
}

export function crearGestion({ request, showToast, submitJsonForm, loadPeople, loadInventory }) {
  const perfil = document.querySelector("#profile-editor");
  const edicion = document.querySelector("#profile-edit-form");
  const rol = document.querySelector("#role-edit-form");
  let persona = null;
  function camposDelRol() {
    for (const campo of rol.querySelectorAll("[data-role]")) {
      campo.hidden = campo.dataset.role !== rol.elements.role.value;
      const entrada = campo.querySelector("input");
      entrada.disabled = campo.hidden;
      entrada.required = !campo.hidden && rol.elements.role.value !== persona?.role;
    }
  }
  rol.elements.role.addEventListener("change", camposDelRol);
  function editar(person, esRol = false) {
    persona = person;
    edicion.reset();
    rol.reset();
    perfil.querySelector("h2").textContent = `${esRol ? "Cambiar rol de" : "Editar"} ${person.full_name}`;
    edicion.hidden = esRol;
    rol.hidden = !esRol;
    for (const nombre of ["first_names", "last_names", "institutional_email"]) {
      edicion.elements[nombre].value = person[nombre] || "";
    }
    rol.elements.role.value = person.role;
    rol.elements.cui.value = person.cui || "";
    camposDelRol();
    document.querySelector("#profile-message").textContent = "";
    perfil.showModal();
  }
  for (const formulario of [edicion, rol]) {
    formulario.addEventListener("submit", async (evento) => {
      evento.preventDefault();
      const boton = formulario.querySelector('[type="submit"]');
      boton.disabled = true;
      try {
        const cambios = Object.fromEntries(new FormData(formulario));
        for (const campo in cambios) if (cambios[campo] === "") delete cambios[campo];
        if (cambios.semester) cambios.semester = Number(cambios.semester);
        const sufijo = formulario === rol ? "/role" : "";
        await request(`/people/${persona.id}${sufijo}`, { method: "PATCH", body: JSON.stringify(cambios) });
        perfil.close();
        showToast("Cambios guardados.");
        if (await request("/me")) await loadPeople();
      } catch (error) {
        document.querySelector("#profile-message").textContent = error.message;
      } finally { boton.disabled = false; }
    });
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
  document.querySelector("#people-filters").addEventListener("submit", (evento) => {
    evento.preventDefault();
    loadPeople().catch((error) => showToast(error.message, true));
  });
  return { editar, editarUnidad };
}
