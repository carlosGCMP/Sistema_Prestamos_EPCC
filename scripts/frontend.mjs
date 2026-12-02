import { execFileSync } from "node:child_process";
import { cpSync, existsSync, mkdirSync, readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";

const frontend = "frontend";
const archivos = readdirSync(frontend);
for (const archivo of archivos) {
  const ruta = join(frontend, archivo);
  if (archivo.endsWith(".js")) execFileSync(process.execPath, ["--check", ruta], { stdio: "inherit" });
  if (!/\.(html|js|css)$/.test(archivo)) continue;
  const contenido = readFileSync(ruta, "utf8");
  if (/^(<<<<<<< |======= *$|>>>>>>> )/m.test(contenido)) throw new Error("Conflicto sin resolver: " + ruta);
  for (const [, recurso] of contenido.matchAll(/(?:from\s+|(?:src|href)=)["'](?:\/|\.\/)([^"'?]+\.(?:js|css))(?:\?[^"']*)?["']/g)) {
    if (!existsSync(join(frontend, recurso))) throw new Error("Recurso ausente en " + ruta + ": " + recurso);
  }
}
if (process.argv[2] === "build") {
  mkdirSync("dist", { recursive: true });
  cpSync(frontend, "dist", { recursive: true });
  console.log("Recursos verificados y copiados a dist/.");
} else {
  console.log("Sintaxis de JavaScript y referencias locales verificadas.");
}
