const temaGuardado = "epcc_tema";
const barraGuardada = "epcc_barra_reducida";
const temaSistema = matchMedia("(prefers-color-scheme: dark)");
const pantallaCompacta = matchMedia("(max-width: 900px)");

export function prepararTema() {
  function aplicarTema() {
    const oscuro = (localStorage.getItem(temaGuardado) || (temaSistema.matches ? "oscuro" : "claro")) === "oscuro";
    document.documentElement.dataset.theme = oscuro ? "oscuro" : "claro";
    document.querySelectorAll("[data-theme-toggle]").forEach((boton) => {
      boton.setAttribute("aria-pressed", String(oscuro));
      boton.querySelector(".theme-label").textContent = oscuro ? "Tema claro" : "Tema oscuro";
    });
  }

  function alternarTema() {
    localStorage.setItem(temaGuardado, document.documentElement.dataset.theme === "oscuro" ? "claro" : "oscuro");
    aplicarTema();
  }

  document.querySelectorAll("[data-theme-toggle]").forEach((boton) => boton.addEventListener("click", alternarTema));
  temaSistema.addEventListener("change", aplicarTema);
  aplicarTema();
}

export function prepararPresentacion() {
  prepararTema();
  const app = document.querySelector("#app-view");
  const menu = document.querySelector("#menu-modulos");
  const perfil = document.querySelector("#menu-cuenta");
  const usuario = document.querySelector("#account-name");
  const resumen = document.querySelector("#account-short");
  new MutationObserver(() => {
    const campos = usuario.textContent.split(" · ");
    const rol = campos.pop();
    resumen.textContent = campos.join(" · ") || rol;
    document.querySelector("#account-role").textContent = campos.length ? rol : "";
  }).observe(usuario, { childList: true, characterData: true, subtree: true });

  let desplegado = false;
  function dibujarMenu() {
    const reducido = !pantallaCompacta.matches && localStorage.getItem(barraGuardada) === "sí";
    app.dataset.rail = reducido ? "reducido" : "completo";
    app.dataset.menu = desplegado ? "abierto" : "cerrado";
    const abierto = pantallaCompacta.matches ? desplegado : !reducido;
    const etiqueta = abierto ? "Contraer menú de módulos" : "Expandir menú de módulos";
    menu.setAttribute("aria-expanded", String(abierto));
    menu.setAttribute("aria-label", etiqueta);
    menu.title = etiqueta;
  }
  function cerrarMenu() {
    desplegado = false;
    dibujarMenu();
  }
  pantallaCompacta.addEventListener("change", cerrarMenu);
  menu.addEventListener("click", () => {
    if (pantallaCompacta.matches) desplegado = !desplegado;
    else localStorage.setItem(barraGuardada, app.dataset.rail === "reducido" ? "no" : "sí");
    dibujarMenu();
  });
  document.querySelectorAll(".nav-link").forEach((boton) => boton.addEventListener("click", cerrarMenu));
  document.addEventListener("keydown", (evento) => {
    if (evento.key !== "Escape" || document.querySelector("dialog[open]")) return;
    if (perfil.open) {
      perfil.open = false;
      perfil.querySelector("summary").focus();
    } else if (pantallaCompacta.matches && desplegado) {
      cerrarMenu();
      menu.focus();
    }
  });
  document.addEventListener("click", (evento) => {
    if (perfil.open && !perfil.contains(evento.target)) perfil.open = false;
  });
  document.querySelector("#logout-button").addEventListener("click", () => { perfil.open = false; });
  dibujarMenu();
}
