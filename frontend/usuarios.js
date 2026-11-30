import { addBadge, askConfirmation, botonAccion, makeCell, roleNames, showToast } from "./ui.js?v=7";

export function crearUsuarios({ request, submitJsonForm, personaActual, actualizarCuenta, abrirSeguimiento }) {
  async function loadPeople() {
    const filtros = new URLSearchParams();
    for (const [campo, valor] of new FormData(document.querySelector("#people-filters"))) {
      if (valor) filtros.set(campo, valor);
    }
    const people = await request(`/people?${filtros}`);
    const body = document.querySelector("#people-table");
    body.replaceChildren();
    for (const person of people) {
      const row = document.createElement("tr");
      makeCell(row, person.full_name);
      makeCell(row, person.institutional_email);
      makeCell(row, roleNames[person.role] || person.role);
      makeCell(row, person.cui);
      makeCell(row, person.is_admin ? "Sí" : "No");
      addBadge(makeCell(row, ""), person.state);
      const actions = document.createElement("td");
      actions.append(botonAccion("Seguimiento", () => abrirSeguimiento(person)));
      actions.append(botonAccion("Editar datos", () => editar(person)));
      if (person.state === "ACTIVA") {
        actions.append(botonAccion("Cambiar rol", () => editar(person, true)));
      }
      if (person.state === "ACTIVA" && person.id !== personaActual()?.id) {
        const deactivate = document.createElement("button");
        deactivate.className = "button small danger";
        deactivate.type = "button";
        deactivate.textContent = "Desactivar";
        deactivate.addEventListener("click", async () => {
          const confirmed = await askConfirmation(
            "Desactivar usuario",
            `¿Desactivar a ${person.full_name}? Ya no podrá iniciar sesión.`,
            "Desactivar",
          );
          if (!confirmed) return;
          try {
            await request(`/people/${person.id}/deactivate`, { method: "POST" });
            showToast("La persona fue desactivada.");
            await loadPeople();
          } catch (error) { showToast(error.message, true); }
        });
        actions.append(deactivate);
      }
      row.append(actions);
      body.append(row);
    }
    document.querySelector("#people-empty").hidden = people.length > 0;
  }

  const perfil = document.querySelector("#profile-editor");
  const edicion = document.querySelector("#profile-edit-form");
  const rol = document.querySelector("#role-edit-form");
  let persona = null;
  function camposDelRol() {
    for (const campo of rol.querySelectorAll("[data-role]")) {
      campo.hidden = campo.dataset.role !== rol.elements.role.value;
      const entrada = campo.querySelector("input");
      entrada.disabled = campo.hidden;
      entrada.required = !campo.hidden && entrada.name !== "student_code" &&
        rol.elements.role.value !== persona?.role;
    }
  }
  rol.elements.role.addEventListener("change", camposDelRol);
  function editar(person, esRol = false) {
    persona = person;
    edicion.reset();
    rol.reset();
    rol.querySelector("details").open = false;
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
        if (cambios.student_code) cambios.student_code = cambios.student_code.trim();
        for (const campo in cambios) if (cambios[campo] === "") delete cambios[campo];
        if (cambios.semester) cambios.semester = Number(cambios.semester);
        const sufijo = formulario === rol ? "/role" : "";
        const actualizada = await request(`/people/${persona.id}${sufijo}`, {
          method: "PATCH", body: JSON.stringify(cambios),
        });
        perfil.close();
        await actualizarCuenta(actualizada);
        showToast("Cambios guardados.");
        if (personaActual()) await loadPeople().catch(() => {
          showToast("Cambios guardados. Pulsa Actualizar para recargar la vista.", true);
        });
      } catch (error) {
        document.querySelector("#profile-message").textContent = error.message;
      } finally { boton.disabled = false; }
    });
  }

  document.querySelector("#people-filters").addEventListener("submit", (evento) => {
    evento.preventDefault();
    loadPeople().catch((error) => showToast(error.message, true));
  });

  document.querySelector('#person-form [name="role"]').addEventListener("change", (event) => {
    const rol = event.target.value;
    const configurar = (selector, visible, requeridos = []) => {
      document.querySelectorAll(selector).forEach((field) => {
        field.hidden = !visible;
        const control = field.querySelector("input, select");
        if (!control) return;
        control.disabled = !visible;
        control.required = visible && requeridos.includes(control.name);
      });
    };
    configurar(".student-field", rol === "ESTUDIANTE", ["cui", "program", "semester"]);
    configurar(".teacher-field", rol === "DOCENTE", ["teacher_code", "specialty"]);
    configurar(".staff-field", rol === "PERSONAL_ADMINISTRATIVO");
    configurar(".employee-field", rol !== "ESTUDIANTE", ["department", "position"]);
    const posicion = document.querySelector('#person-form [name="position"]');
    const cargoActual = posicion.value.trim();
    if (rol === "DOCENTE" && (!cargoActual || cargoActual === "Personal EPCC")) posicion.value = "Docente";
    if (rol === "PERSONAL_ADMINISTRATIVO" && (!cargoActual || cargoActual === "Docente")) posicion.value = "Personal EPCC";
    const departamento = document.querySelector('#person-form [name="department"]');
    if (!departamento.value.trim()) departamento.value = "EPCC";
    document.querySelectorAll(".admin-attribution-field").forEach((field) => {
      field.hidden = rol === "ESTUDIANTE";
      field.querySelector("input").disabled = rol === "ESTUDIANTE";
    });
    if (event.target.value === "ESTUDIANTE") document.querySelector('[name="is_admin"]').checked = false;
  });
  document.querySelector('#person-form [name="role"]').dispatchEvent(new Event("change"));
  document.querySelector("#person-form").addEventListener("reset", () => {
    document.querySelector("#person-form .student-field[open]")?.removeAttribute("open");
    queueMicrotask(() => document.querySelector('#person-form [name="role"]').dispatchEvent(new Event("change")));
  });
  document.querySelector("#person-form").addEventListener("submit", (event) => {
    event.preventDefault();
    const form = event.currentTarget;
    const selectedRole = form.elements.role.value;
    submitJsonForm(form, "/people", (data) => {
      const person = Object.fromEntries(data);
      // Los campos de perfil deshabilitados no viajan en FormData.
      person.cui = (person.cui ?? "").trim() || null;
      person.first_names = person.first_names.trim();
      person.last_names = person.last_names.trim();
      person.start_date ||= new Intl.DateTimeFormat("sv-SE", { timeZone: "America/Lima" }).format();
      person.end_date = person.end_date || null;
      if (person.end_date && person.end_date <= person.start_date) throw new Error("La fecha de fin debe ser posterior a la fecha de inicio, o quedar vacía.");
      person.is_admin = selectedRole !== "ESTUDIANTE" && data.get("is_admin") === "on";
      person.student_code = person.student_code?.trim() || null;
      person.semester = person.semester ? Number(person.semester) : null;
      for (const field of ["student_code", "program", "teacher_code", "specialty"]) person[field] ||= null;
      return person;
    }, "Usuario creado.", loadPeople);
  });

  function limpiar() {
    persona = null;
    document.querySelector("#person-form").reset();
    document.querySelector("#people-filters").reset();
    edicion.reset();
    rol.reset();
  }

  return { cargar: loadPeople, limpiar };
}
