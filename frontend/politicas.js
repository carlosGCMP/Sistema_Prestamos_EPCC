import {
  agregarFila, botonSeguro as boton, dateLabel, fechaLima, fillSelect, makeCell, mostrarDetalle, showToast,
} from "./ui.js?v=7";

export function crearPoliticas({ request, submitJsonForm, isAdmin, puedeSolicitar }) {
  const formularioPolitica = document.querySelector("#policy-form");
  const versionContexto = document.querySelector("#policy-version-context");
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
      versionContexto.hidden = true;
      formularioPolitica.elements.role.dispatchEvent(new Event("change"));
      await cargarPoliticas();
    });
  });

  async function cargarPoliticas() {
    const filtros = document.querySelector("#policy-filters");
    const consulta = new URLSearchParams();
    for (const [clave, valor] of new FormData(filtros)) {
      if (valor) consulta.set(clave, valor);
    }
    const [tipos, resultado] = await Promise.all([request("/inventory/types"), request(`/policies?${consulta}`)]);
    fillSelect(filtros.elements.item_type_id, tipos, (tipo) => tipo.name, "Todos los tipos");
    filtros.elements.item_type_id.disabled = false;
    const formularioConsulta = document.querySelector("#policy-lookup");
    fillSelect(formularioConsulta.elements.item_type_id, tipos, (tipo) => tipo.name, "Selecciona tipo");
    if (isAdmin()) {
      const personas = await request("/people?limit=500");
      const solicitantes = personas.filter((persona) => persona.state === "ACTIVA" &&
        persona.applicant_id && ["ESTUDIANTE", "DOCENTE"].includes(persona.role));
      fillSelect(formularioConsulta.elements.person_id, solicitantes, (persona) => persona.full_name,
        puedeSolicitar() ? "Mi política" : "Selecciona estudiante o docente");
      formularioConsulta.elements.person_id.required = !puedeSolicitar();
      formularioConsulta.querySelector('[type="submit"]').disabled = !puedeSolicitar() && solicitantes.length === 0;
    }
    const tiposActivos = tipos.filter((tipo) => tipo.active);
    fillSelect(formularioPolitica.elements.item_type_id, tiposActivos, (tipo) => tipo.name, "Selecciona tipo de bien");
    formularioPolitica.querySelector('button[type="submit"]').disabled = tiposActivos.length === 0;
    const cuerpo = document.querySelector("#policies-table");
    cuerpo.replaceChildren();
    for (const politica of resultado) {
      const elemento = agregarFila(cuerpo, [
        tipos.find((tipo) => tipo.id === politica.item_type_id)?.name || politica.item_type_id,
        politica.role === "ESTUDIANTE" ? "Estudiante" : "Docente", politica.version,
        politica.max_units, politica.max_duration, politica.permitted ? "Permitido" : "No permitido",
        politica.valid_until ? `${dateLabel(politica.valid_from)} → ${dateLabel(politica.valid_until)}`
          : `Desde ${dateLabel(politica.valid_from)}`,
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
          versionContexto.textContent = `Creando una versión a partir de ${politica.name} (versión ${politica.version}).`;
          versionContexto.hidden = false;
          formularioPolitica.scrollIntoView({ behavior: "smooth" });
          formularioPolitica.elements.max_duration.focus({ preventScroll: true });
        }));
        acciones.append(boton("Ver versión", async () => {
          const historial = await request(`/policies/${politica.id}/history`);
          mostrarDetalle(`Historial: ${politica.name}`, historial.map((texto) => {
            const version = JSON.parse(texto);
            return `Versión ${version.version}: ${version.max_duration} días, ${version.max_units} bienes simultáneos; ${version.permitted ? "reservas permitidas" : "reservas no permitidas"}. Publicada para ${version.role}.`;
          }));
        }));
      }
    }
    document.querySelector("#policies-empty").hidden = resultado.length > 0;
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

  function limpiar() {
    formularioPolitica.reset();
    versionContexto.hidden = true;
    document.querySelector("#policy-lookup").reset();
    document.querySelector("#policy-result").textContent = "";
  }

  return { cargar: cargarPoliticas, limpiar };
}
