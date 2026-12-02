import {
  mostrarEstado, pedirConfirmacion, pedirMotivo, botonAccion, mostrarFechaLima, agregarCelda, mostrarAviso, crearPaginacion,
} from "./interfaz.js?v=14";

export function crearReservas({
  solicitarApi, esAdministrador, puedeSolicitar, personaActual, seleccionarOtroHorario, abrirEntrega,
}) {
  const cuerpo = document.querySelector("#reservations-table");
  const paginacion = crearPaginacion("#reservations-pagination", (parametros) => {
    const consulta = new URLSearchParams(parametros);
    if (esAdministrador()) consulta.set("prioritize", true);
    return solicitarApi("/reservations?" + consulta);
  }, mostrarReservas, (error) => mostrarAviso(error.message, true));

  function mostrarReservas(reservas) {
    cuerpo.replaceChildren();
    for (const reserva of reservas) {
      const fila = document.createElement("tr");
      agregarCelda(fila, `${reserva.unit_code} · ${reserva.unit_name}`);
      if (esAdministrador()) agregarCelda(fila, reserva.applicant_name);
      agregarCelda(fila, mostrarFechaLima(reserva.starts_at));
      agregarCelda(fila, mostrarFechaLima(reserva.ends_at));
      agregarCelda(fila, reserva.intended_use);
      const fase = reserva.operational_state;
      const vencidaSinRevision = fase === "SIN_REVISION";
      const titular = reserva.applicant_id === personaActual()?.applicant_id;
      const puedeRechazar = esAdministrador() && reserva.state === "PENDIENTE";
      mostrarEstado(agregarCelda(fila, ""), fase);
      agregarCelda(fila, reserva.decision_reason || (vencidaSinRevision ? "Llegó la hora de inicio sin confirmación." : null));
      const acciones = document.createElement("td");
      const avisoDecision = document.createElement("p");
      if (puedeRechazar && !titular && fase === "PENDIENTE") {
        acciones.append(botonAccion("Confirmar", () => decidirReserva(reserva.id, avisoDecision, true), "primary"), " ");
        acciones.append(botonAccion("Confirmar para retiro ahora", () => decidirReserva(reserva.id, avisoDecision, true, true)), " ");
      }
      if (puedeRechazar) {
        acciones.append(botonAccion("Rechazar", () => decidirReserva(reserva.id, avisoDecision, false), "danger"), " ");
      }
      if (["PENDIENTE", "CONFIRMADA"].includes(reserva.state) &&
        (esAdministrador() || ["PENDIENTE", "POR_INICIAR"].includes(fase)) && !(vencidaSinRevision && puedeRechazar)) {
        acciones.append(botonAccion("Cancelar", () => cancelarReserva(reserva.id), "quiet"));
      }
      if (vencidaSinRevision && titular && puedeSolicitar()) {
        acciones.append(botonAccion("Solicitar otro horario", async () => {
          try {
            const unidades = await solicitarApi(`/inventory/units?search=${encodeURIComponent(reserva.unit_code)}`);
            const unidad = unidades.find((entrada) => entrada.id === reserva.unit_id);
            if (!unidad) throw new Error("El ejemplar original no está en el catálogo.");
            seleccionarOtroHorario(unidad, reserva.intended_use);
          } catch (error) { mostrarAviso(error.message, true); }
        }));
      }
      if (esAdministrador() && fase === "EN_CURSO") {
        acciones.append(botonAccion("Registrar entrega", async () => {
          try {
            await abrirEntrega(reserva.id);
          } catch (error) { mostrarAviso(error.message, true); }
        }));
      }
      if (puedeRechazar) {
        avisoDecision.className = "feedback error";
        avisoDecision.setAttribute("role", "alert");
        avisoDecision.hidden = true;
        acciones.append(avisoDecision);
      }
      fila.append(acciones);
      cuerpo.append(fila);
    }
    document.querySelector("#reservations-empty").hidden = reservas.length > 0;
  }

  async function decidirReserva(reservaId, aviso, confirmar, retiroInmediato = false) {
    if (retiroInmediato && !await pedirConfirmacion(
      "Confirmar para retiro ahora",
      "Se comprobará si el ejemplar está disponible desde ahora durante el tiempo de uso solicitado. Si lo está, podrás registrar la entrega.",
      "Confirmar retiro ahora",
    )) return;
    const motivo = confirmar ? null : await pedirMotivo(
      "Rechazar reserva",
      "Indica el motivo que se guardará en la solicitud.",
      "Rechazar",
    );
    if (!confirmar && !motivo) return;
    aviso.hidden = true;
    try {
      await solicitarApi(`/reservations/${reservaId}/decision`, {
        method: "POST", body: JSON.stringify({
          confirm: confirmar, reason: motivo?.trim() || null, pickup_now: retiroInmediato,
        }),
      });
    } catch (error) {
      aviso.textContent = error.message;
      aviso.hidden = false;
      return;
    }
    const mensaje = retiroInmediato ? "Reserva confirmada. Ya puedes registrar la entrega."
      : confirmar ? "Reserva confirmada." : "Reserva rechazada.";
    try {
      await paginacion.cargar();
      mostrarAviso(mensaje);
    } catch {
      mostrarAviso("La decisión se guardó. Pulsa Actualizar para recargar la vista.");
    }
  }

  async function cancelarReserva(reservaId) {
    const administrando = esAdministrador();
    const motivo = administrando
      ? await pedirMotivo("Cancelar reserva", "Indica el motivo que quedará en el historial.", "Cancelar reserva")
      : null;
    if (administrando ? !motivo : !await pedirConfirmacion(
      "Cancelar reserva", "La solicitud quedará cancelada en tu historial.", "Cancelar reserva",
    )) return;
    try {
      const consulta = motivo ? `?reason=${encodeURIComponent(motivo.trim())}` : "";
      await solicitarApi(`/reservations/${reservaId}/cancel${consulta}`, { method: "POST" });
      mostrarAviso("Reserva cancelada.");
      await paginacion.cargar();
    } catch (error) { mostrarAviso(error.message, true); }
  }

  return paginacion;
}
