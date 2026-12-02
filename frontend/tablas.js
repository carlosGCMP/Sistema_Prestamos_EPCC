const numerico = new Intl.Collator("es-PE", { numeric: true, sensitivity: "base" });

function textoBusqueda(valor) {
  return valor.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase().trim();
}

function valorOrden(celda) {
  const valor = celda.textContent.trim();
  const fecha = valor.match(/^(\d{2})\/(\d{2})\/(\d{4})(.*)$/);
  return fecha ? fecha[3] + fecha[2] + fecha[1] + fecha[4] : valor;
}

export function prepararTablas() {
  const reinicios = [];
  for (const region of document.querySelectorAll(".table-wrap")) {
    const tabla = region.querySelector("table");
    const cuerpo = tabla.tBodies[0];
    const encabezados = [...tabla.tHead.rows[0].cells];
    encabezados.forEach((celda) => { celda.scope = "col"; });
    const nombre = tabla.ariaLabel || region.closest(".panel")?.querySelector("h2")?.textContent || "Resultados";
    region.setAttribute("role", "region");
    region.setAttribute("aria-label", nombre);
    region.tabIndex = 0;

    const controles = document.createElement("div");
    controles.className = "table-tools";
    controles.innerHTML = '<label>Buscar en filas cargadas<input type="search" maxlength="100"></label><label>Ordenar por<select></select></label><p role="status"></p>';
    const [busqueda, orden, informacion] = controles.querySelectorAll("input, select, p");
    region.before(controles);
    const aviso = document.createElement("p");
    aviso.className = "scroll-help";
    aviso.textContent = "Desliza la tabla para ver las demás columnas.";
    controles.after(aviso);

    const opciones = () => {
      const seleccionado = orden.value;
      orden.replaceChildren(new Option("Orden de la bandeja", ""));
      let columna = 0;
      for (const celda of encabezados) {
        if (celda.hidden) continue;
        if (!["Acciones", "Motivo"].includes(celda.textContent.trim())) {
          for (const [direccion, texto] of [[1, "ascendente"], [-1, "descendente"]]) {
            orden.add(new Option(celda.textContent.trim() + " · " + texto, columna + ":" + direccion));
          }
        }
        columna += 1;
      }
      orden.value = [...orden.options].some((opcion) => opcion.value === seleccionado) ? seleccionado : "";
    };

    let filas = [];
    const observer = new MutationObserver(() => {
      filas = [...cuerpo.rows];
      opciones();
      aplicar();
    });

    function aplicar() {
      controles.hidden = filas.length === 0;
      const termino = textoBusqueda(busqueda.value);
      const [columna, direccion] = orden.value.split(":").map(Number);
      const ordenadas = orden.value ? [...filas].sort((a, b) =>
        direccion * numerico.compare(valorOrden(a.cells[columna]), valorOrden(b.cells[columna]))) : filas;
      const claves = termino.split(/\s+/).filter(Boolean);
      let visibles = 0;
      observer.disconnect();
      for (const fila of ordenadas) {
        const datos = textoBusqueda(fila.textContent);
        fila.hidden = !claves.every((clave) => datos.includes(clave));
        if (!fila.hidden) visibles += 1;
        cuerpo.append(fila);
      }
      observer.observe(cuerpo, { childList: true });
      informacion.textContent = !termino ? "" : visibles ? visibles + " de " + filas.length + " filas" : "Sin coincidencias. Ajusta la búsqueda o cambia de página.";
      aviso.hidden = !filas.length || region.scrollWidth <= region.clientWidth;
    }
    busqueda.addEventListener("input", aplicar);
    orden.addEventListener("change", aplicar);
    new ResizeObserver(() => { aviso.hidden = !filas.length || region.scrollWidth <= region.clientWidth; }).observe(region);
    aplicar();
    reinicios.push(() => { busqueda.value = orden.value = ""; });
  }
  return () => { reinicios.forEach((reiniciar) => reiniciar()); };
}
