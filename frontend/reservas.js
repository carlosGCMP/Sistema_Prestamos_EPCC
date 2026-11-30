import {
  addBadge, askConfirmation, askReason, botonAccion, dateLabel, makeCell, showToast,
} from "./ui.js?v=7";

export function crearReservas({
  request, isAdmin, puedeSolicitar, personaActual, actualizarEntregas, seleccionarOtroHorario, abrirEntrega,
}) {
  async function loadReservations() {
    const reservations = await request("/reservations");
    actualizarEntregas(reservations);
    const body = document.querySelector("#reservations-table");
    body.replaceChildren();
    for (const reservation of reservations) {
      const row = document.createElement("tr");
      makeCell(row, `${reservation.unit_code} · ${reservation.unit_name}`);
      if (isAdmin()) makeCell(row, reservation.applicant_name);
      makeCell(row, dateLabel(reservation.starts_at));
      makeCell(row, dateLabel(reservation.ends_at));
      makeCell(row, reservation.intended_use);
      const fase = reservation.operational_state;
      const vencidaSinRevision = fase === "SIN_REVISION";
      const titular = reservation.applicant_id === personaActual()?.applicant_id;
      const puedeRechazar = isAdmin() && reservation.state === "PENDIENTE" && !titular;
      addBadge(makeCell(row, ""), fase);
      makeCell(row, reservation.decision_reason || (vencidaSinRevision ? "Llegó la hora de inicio sin confirmación." : null));
      const actions = document.createElement("td");
      if (puedeRechazar && fase === "PENDIENTE") {
        const accept = document.createElement("button");
        accept.className = "button small primary";
        accept.type = "button";
        accept.textContent = "Confirmar";
        accept.addEventListener("click", () => decideReservation(reservation.id, true));
        actions.append(accept, document.createTextNode(" "));
      }
      if (puedeRechazar) {
        const reject = document.createElement("button");
        reject.className = "button small danger";
        reject.type = "button";
        reject.textContent = "Rechazar";
        reject.addEventListener("click", () => decideReservation(reservation.id, false));
        actions.append(reject, document.createTextNode(" "));
      }
      if (["PENDIENTE", "CONFIRMADA"].includes(reservation.state) &&
        (isAdmin() || ["PENDIENTE", "POR_INICIAR"].includes(fase)) && !(vencidaSinRevision && puedeRechazar)) {
        const cancel = document.createElement("button");
        cancel.className = "button small quiet";
        cancel.type = "button";
        cancel.textContent = "Cancelar";
        cancel.addEventListener("click", () => cancelReservation(reservation.id));
        actions.append(cancel);
      }
      if (vencidaSinRevision && titular && puedeSolicitar()) {
        actions.append(botonAccion("Solicitar otro horario", async () => {
          try {
            const unidades = await request(`/inventory/units?search=${encodeURIComponent(reservation.unit_code)}`);
            const unidad = unidades.find((entrada) => entrada.id === reservation.unit_id);
            if (!unidad) throw new Error("El ejemplar original no está en el catálogo.");
            seleccionarOtroHorario(unidad, reservation.intended_use);
          } catch (error) { showToast(error.message, true); }
        }));
      }
      if (isAdmin() && fase === "EN_CURSO") {
        actions.append(botonAccion("Registrar entrega", async () => {
          try {
            await abrirEntrega(reservation.id);
          } catch (error) { showToast(error.message, true); }
        }));
      }
      row.append(actions);
      body.append(row);
    }
    document.querySelector("#reservations-empty").hidden = reservations.length > 0;
  }

  async function decideReservation(reservationId, confirm) {
    const reason = confirm ? null : await askReason(
      "Rechazar reserva",
      "Indica el motivo que se guardará en la solicitud.",
      "Rechazar",
    );
    if (!confirm && !reason) return;
    try {
      await request(`/reservations/${reservationId}/decision`, {
        method: "POST", body: JSON.stringify({ confirm, reason: reason?.trim() || null }),
      });
      showToast(confirm ? "Reserva confirmada." : "Reserva rechazada.");
      await loadReservations();
    } catch (error) { showToast(error.message, true); }
  }

  async function cancelReservation(reservationId) {
    const administrando = isAdmin();
    const motivo = administrando
      ? await askReason("Cancelar reserva", "Indica el motivo que quedará en el historial.", "Cancelar reserva")
      : null;
    if (administrando ? !motivo : !await askConfirmation(
      "Cancelar reserva", "La solicitud quedará cancelada en tu historial.", "Cancelar reserva",
    )) return;
    try {
      const consulta = motivo ? `?reason=${encodeURIComponent(motivo.trim())}` : "";
      await request(`/reservations/${reservationId}/cancel${consulta}`, { method: "POST" });
      showToast("Reserva cancelada.");
      await loadReservations();
    } catch (error) { showToast(error.message, true); }
  }

  return { cargar: loadReservations };
}
