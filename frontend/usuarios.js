import { mostrarErrorFormulario } from "./formularios.js?v=17";
import { mostrarEstado, pedirConfirmacion, botonAccion, agregarCelda, nombresRoles, mostrarAviso } from "./interfaz.js?v=17";

export function crearUsuarios({ solicitarApi, enviarFormularioJson, personaActual, actualizarCuenta, abrirSeguimiento }) {
  async function cargarPersonas() {
    const filtros = new URLSearchParams();
    for (const [campo, valor] of new FormData(document.querySelector("#people-filters"))) {
      if (valor) filtros.set(campo, valor);
    }
    const personas = await solicitarApi(`/people?${filtros}`);
    const cuerpo = document.querySelector("#people-table");
    cuerpo.replaceChildren();
    for (const registro of personas) {
      const fila = document.createElement("tr");
      agregarCelda(fila, registro.full_name);
      agregarCelda(fila, registro.institutional_email);
      agregarCelda(fila, nombresRoles[registro.role] || registro.role);
      agregarCelda(fila, registro.cui);
      agregarCelda(fila, registro.is_admin ? "Sí" : "No");
      mostrarEstado(agregarCelda(fila, ""), registro.state);
      const acciones = document.createElement("td");
      acciones.append(botonAccion("Seguimiento", () => abrirSeguimiento(registro)));
      acciones.append(botonAccion("Editar datos", () => editar(registro)));
      if (registro.state === "ACTIVA") {
        acciones.append(botonAccion("Cambiar rol", () => editar(registro, true)));
      }
      if (registro.id !== personaActual()?.id) {
        const mensaje = document.createElement("p");
        mensaje.className = "form-message";
        mensaje.setAttribute("role", "alert");
        mensaje.hidden = true;
        const gestionar = (operacion) => cambiarCuenta(registro, operacion, mensaje);
        if (registro.account_active !== null) {
          acciones.append(registro.state === "ACTIVA" && registro.account_active
            ? botonAccion("Desactivar", () => gestionar("desactivar"), "danger")
            : botonAccion("Activar", () => gestionar("activar")));
        }
        acciones.append(botonAccion("Eliminar", () => gestionar("eliminar"), "danger"), mensaje);
      }
      fila.append(acciones);
      cuerpo.append(fila);
    }
    document.querySelector("#people-empty").hidden = personas.length > 0;
  }

  const operaciones = {
    activar: { titulo: "Activar", ruta: "/activate", detalle: "Podrá volver a iniciar sesión.", resultado: "Cuenta activada." },
    desactivar: { titulo: "Desactivar", ruta: "/deactivate", detalle: "Ya no podrá iniciar sesión.", resultado: "Cuenta desactivada." },
    eliminar: { titulo: "Eliminar", ruta: "", detalle: "Esta acción elimina la cuenta y no se puede deshacer.", resultado: "Cuenta eliminada." },
  };
  async function cambiarCuenta(registro, operacion, mensaje) {
    const { titulo, ruta, detalle, resultado } = operaciones[operacion];
    if (!await pedirConfirmacion(
      `${titulo} usuario`, `¿${titulo} a ${registro.full_name}? ${detalle}`, titulo,
    )) return;
    mensaje.hidden = true;
    try {
      await solicitarApi(`/people/${registro.id}${ruta}`, { method: ruta ? "POST" : "DELETE" });
    } catch (error) {
      mensaje.textContent = error.message;
      mensaje.hidden = false;
      return;
    }
    try {
      await cargarPersonas();
      mostrarAviso(resultado);
    } catch {
      mostrarAviso(`${resultado} Pulsa Actualizar para recargar la vista.`, true);
    }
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
  function editar(registro, esRol = false) {
    persona = registro;
    edicion.reset();
    rol.reset();
    rol.querySelector("details").open = false;
    perfil.querySelector("h2").textContent = `${esRol ? "Cambiar rol de" : "Editar"} ${registro.full_name}`;
    edicion.hidden = esRol;
    rol.hidden = !esRol;
    for (const nombre of ["first_names", "last_names", "institutional_email"]) {
      edicion.elements[nombre].value = registro[nombre] || "";
    }
    rol.elements.role.value = registro.role;
    rol.elements.cui.value = registro.cui || "";
    camposDelRol();
    document.querySelector("#profile-message").textContent = "";
    perfil.showModal();
  }
  for (const formulario of [edicion, rol]) {
    formulario.addEventListener("submit", async (evento) => {
      evento.preventDefault();
      const boton = formulario.querySelector('[type="submit"]');
      if (boton.disabled) return;
      boton.disabled = true;
      try {
        const cambios = Object.fromEntries(new FormData(formulario));
        if (cambios.student_code) cambios.student_code = cambios.student_code.trim();
        for (const campo in cambios) if (cambios[campo] === "") delete cambios[campo];
        if (cambios.semester) cambios.semester = Number(cambios.semester);
        const sufijo = formulario === rol ? "/role" : "";
        const actualizada = await solicitarApi(`/people/${persona.id}${sufijo}`, {
          method: "PATCH", body: JSON.stringify(cambios),
        });
        perfil.close();
        await actualizarCuenta(actualizada);
        mostrarAviso("Cambios guardados.");
        if (personaActual()) await cargarPersonas().catch(() => {
          mostrarAviso("Cambios guardados. Pulsa Actualizar para recargar la vista.", true);
        });
      } catch (error) {
        mostrarErrorFormulario(formulario, document.querySelector("#profile-message"), error);
      } finally { boton.disabled = false; }
    });
  }

  document.querySelector("#people-filters").addEventListener("submit", (evento) => {
    evento.preventDefault();
    cargarPersonas().catch((error) => mostrarAviso(error.message, true));
  });

  document.querySelector('#person-form [name="role"]').addEventListener("change", (evento) => {
    const rol = evento.target.value;
    const configurar = (selector, visible, requeridos = []) => {
      document.querySelectorAll(selector).forEach((campo) => {
        campo.hidden = !visible;
        const control = campo.querySelector("input, select");
        if (!control) return;
        control.disabled = !visible;
        control.required = visible && requeridos.includes(control.name);
      });
    };
    configurar(".student-field", rol === "ESTUDIANTE", ["cui", "semester"]);
    configurar(".teacher-field", rol === "DOCENTE", ["teacher_code", "specialty"]);
    configurar(".staff-field", rol === "PERSONAL_ADMINISTRATIVO");
    configurar(".employee-field", rol !== "ESTUDIANTE", ["department", "position"]);
    const posicion = document.querySelector('#person-form [name="position"]');
    const cargoActual = posicion.value.trim();
    if (rol === "DOCENTE" && (!cargoActual || cargoActual === "Personal EPCC")) posicion.value = "Docente";
    if (rol === "PERSONAL_ADMINISTRATIVO" && (!cargoActual || cargoActual === "Docente")) posicion.value = "Personal EPCC";
    const departamento = document.querySelector('#person-form [name="department"]');
    if (!departamento.value.trim()) departamento.value = "EPCC";
    document.querySelectorAll(".admin-attribution-field").forEach((campo) => {
      campo.hidden = rol === "ESTUDIANTE";
      campo.querySelector("input").disabled = rol === "ESTUDIANTE";
    });
    if (evento.target.value === "ESTUDIANTE") document.querySelector('[name="is_admin"]').checked = false;
  });
  document.querySelector('#person-form [name="role"]').dispatchEvent(new Event("change"));
  const altaPersona = document.querySelector("#person-form");
  const correoPrevio = document.querySelector("#person-email-preview");
  const camposCorreo = ["first_names", "first_surname", "second_surname"];
  function mostrarCorreo() {
    const normalizar = (valor) => valor.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f\s'’\-]/g, "");
    const [nombre, primero, segundo] = camposCorreo.map((campo) => altaPersona.elements[campo].value.trim());
    const partes = [nombre.split(/\s+/)[0], primero, segundo].map(normalizar);
    const local = (partes[0][0] || "") + partes[1] + (partes[2][0] || "");
    correoPrevio.value = partes.every((parte) => /^[a-z]+$/.test(parte)) && local.length <= 64
      ? `${local}@unsa.edu.pe` : "";
  }
  altaPersona.addEventListener("input", ({ target }) => {
    if (camposCorreo.includes(target.name)) mostrarCorreo();
  });
  altaPersona.addEventListener("reset", () => {
    document.querySelector("#person-form .student-field[open]")?.removeAttribute("open");
    queueMicrotask(() => {
      altaPersona.elements.role.dispatchEvent(new Event("change"));
      mostrarCorreo();
    });
  });
  altaPersona.addEventListener("submit", (evento) => {
    evento.preventDefault();
    const formulario = evento.currentTarget;
    const rolElegido = formulario.elements.role.value;
    enviarFormularioJson(formulario, "/people", (datos) => {
      const registro = Object.fromEntries(datos);
      // Los campos de perfil deshabilitados no viajan en FormData.
      registro.cui = (registro.cui ?? "").trim() || null;
      for (const campo of camposCorreo) registro[campo] = registro[campo].trim();
      registro.start_date ||= new Intl.DateTimeFormat("sv-SE", { timeZone: "America/Lima" }).format();
      registro.end_date = registro.end_date || null;
      if (registro.end_date && registro.end_date <= registro.start_date) throw new Error("La fecha de fin debe ser posterior a la fecha de inicio, o quedar vacía.");
      registro.is_admin = rolElegido !== "ESTUDIANTE" && datos.get("is_admin") === "on";
      registro.student_code = registro.student_code?.trim() || null;
      registro.semester = registro.semester ? Number(registro.semester) : null;
      for (const campo of ["student_code", "teacher_code", "specialty"]) registro[campo] ||= null;
      return registro;
    }, "Usuario creado.", cargarPersonas);
  });

  function limpiar() {
    persona = null;
    document.querySelector("#person-form").reset();
    document.querySelector("#people-filters").reset();
    edicion.reset();
    rol.reset();
  }

  return { cargar: cargarPersonas, limpiar };
}
