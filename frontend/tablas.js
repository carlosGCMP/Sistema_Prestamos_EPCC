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

    const porPagina = ["units-table", "people-table"].includes(cuerpo.id) ? 15 : Infinity;
    const paginas = document.createElement("div");
    paginas.className = "action-row";
    paginas.hidden = true;
    paginas.innerHTML = '<button type="button" class="button secondary">Anterior</button><span role="status"></span><button type="button" class="button secondary">Siguiente</button>';
    const [anterior, estadoPagina, siguiente] = paginas.children;
    if (Number.isFinite(porPagina)) region.after(paginas);
    let pagina = 0;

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
      pagina = 0;
      aplicar();
    });

    function aplicar() {
      controles.hidden = filas.length === 0;
      const termino = textoBusqueda(busqueda.value);
      const [columna, direccion] = orden.value.split(":").map(Number);
      const ordenadas = orden.value ? [...filas].sort((a, b) =>
        direccion * numerico.compare(valorOrden(a.cells[columna]), valorOrden(b.cells[columna]))) : filas;
      const claves = termino.split(/\s+/).filter(Boolean);
      const coinciden = ordenadas.filter((fila) => {
        const datos = textoBusqueda(fila.textContent);
        return claves.every((clave) => datos.includes(clave));
      });
      const visibles = new Set(Number.isFinite(porPagina) ? coinciden.slice(pagina * porPagina, (pagina + 1) * porPagina) : coinciden);
      observer.disconnect();
      for (const fila of ordenadas) {
        fila.hidden = !visibles.has(fila);
        cuerpo.append(fila);
      }
      observer.observe(cuerpo, { childList: true });
      informacion.textContent = !termino ? "" : coinciden.length ? coinciden.length + " de " + filas.length + " filas" : "Sin coincidencias. Ajusta la búsqueda o cambia de página.";
      const total = Math.ceil(coinciden.length / porPagina);
      paginas.hidden = total < 2;
      anterior.disabled = pagina === 0;
      siguiente.disabled = pagina + 1 >= total;
      estadoPagina.textContent = total > 1 ? "Página " + (pagina + 1) + " de " + total + " · filas cargadas" : "";
      aviso.hidden = !filas.length || region.scrollWidth <= region.clientWidth;
    }
    const reiniciarPagina = () => { pagina = 0; aplicar(); };
    busqueda.addEventListener("input", reiniciarPagina);
    orden.addEventListener("change", reiniciarPagina);
    anterior.addEventListener("click", () => { pagina -= 1; aplicar(); });
    siguiente.addEventListener("click", () => { pagina += 1; aplicar(); });
    new ResizeObserver(() => { aviso.hidden = !filas.length || region.scrollWidth <= region.clientWidth; }).observe(region);
    aplicar();
    reinicios.push(() => { busqueda.value = orden.value = ""; });
  }
  return () => { reinicios.forEach((reiniciar) => reiniciar()); };
}
