# Sistema de Préstamos EPCC

Sistema de préstamos de bienes de la EPCC con interfaz web y API en Python.

## Estado actual

Están habilitados usuarios, catálogo e inventario, reservas, préstamos, reportes y sanciones. La interfaz utiliza HTML, CSS y JavaScript nativo y consume la API desde el mismo servidor.

El recorrido es **solicitar reserva → confirmar → entregar → devolver**. Se aplican las reglas de cuenta activa, disponibilidad, máximo de **2 bienes simultáneos por persona y tipo**, duración de hasta **3 días corridos para estudiantes y 7 para docentes**, prevención de cruces, aprobación administrativa sin autoconfirmación y cancelación controlada. Las restricciones vigentes o programadas en la base siguen aplicándose, y las reservas confirmadas y los préstamos conservan sus condiciones aprobadas.

El perfil estudiantil conserva CUI, programa y semestre de avance en Usuarios. Sanciones registra advertencias y bloqueos de nuevas reservas con motivo, apelación y resolución. Las condiciones de acceso y el horario, de lunes a viernes en hora de Lima, se explican en la [guía de reglas y uso](docs/13-politicas-y-guia-de-uso.md).

Reportes reúne totales, estados y seguimiento de reservas y préstamos por persona o unidad. Para probar el conjunto de módulos y consultar las decisiones de esta rama, abre la [guía de consolidación](docs/17-consolidacion-implementada.md).

El esquema físico utiliza las 43 tablas de los SQL originales, más `bien` y `prestamo`, con nombres y columnas en español e identificadores BIGINT. Se conservan las 45 tablas, incluidas las de historial académico y las que guardan las reglas de préstamo. El arranque valida las tablas existentes, crea solo las faltantes e inicializa catálogos y reglas por rol y tipo donde todavía no existen. No se necesita una migración para retirar las pantallas y rutas de Vinculación Académica y Políticas. Consulta las relaciones en [esquema en español](docs/12-esquema-espanol.md).

## Tecnologías

- Python 3.13 y FastAPI.
- HTML, CSS y JavaScript nativo para el frontend básico, servido por FastAPI.
- SQLAlchemy 2, Psycopg 3 y PostgreSQL 16.
- Pydantic, JWT y Argon2id.
- pytest, Ruff, mypy y Docker Compose.

## Inicio rápido

Requisitos: Python 3.13 o posterior, Docker y Docker Compose.

```bash
test -f .env || cp .env.example .env
docker compose up -d db
python -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
uvicorn app.main:app --reload
```

No sobrescribas `.env` si ya tiene tu configuración. PostgreSQL se espera hasta 30 segundos (configurable con `DATABASE_WAIT_SECONDS`). Si una tabla existente es incompatible, el arranque se detiene con una explicación; no modifica ni convierte sus datos.

El esquema anterior con UUID y tablas en inglés no se transforma automáticamente ni se mezcla con el nuevo. Su recreación requiere autorización y respaldo. Las tablas de capacidades fuera del alcance no habilitan sus procesos por sí solas.

En Windows 11 con Docker Desktop y contenedores Linux, usa PowerShell:

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
docker compose up -d db
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
uvicorn app.main:app --reload
```

La documentación interactiva está en `http://127.0.0.1:8000/docs`; readiness está en `http://127.0.0.1:8000/health/ready`.

Las tablas se crean automáticamente, pero no se inventan credenciales. Si todavía no existe un administrador, créalo una sola vez desde otra terminal con el entorno virtual activado:

```bash
python -m app.bootstrap_admin
```

Introduce documento, nombres, apellidos, correo y usuario; no hay valores predeterminados.
Los campos vacíos o inválidos se vuelven a pedir. La contraseña debe tener entre 12 y
128 caracteres y no se muestra al escribirla. Usa `Ctrl+C` para cancelar sin crear cuentas.
Espera el mensaje de creación exitosa antes de iniciar sesión en la plataforma.

Si el comando falla **antes de pedir los datos**, revisa el aviso de configuración:
indicará la variable que falta o es inválida, sin mostrar su valor. `.env` se carga
desde el directorio actual, así que ejecuta el comando desde la raíz del proyecto.
Para asegurar el intérprete correcto en Linux puedes usar directamente:

```bash
./.venv/bin/python -m app.bootstrap_admin
```

En Windows, el equivalente es `.\.venv\Scripts\python.exe -m app.bootstrap_admin`.
No sobrescribas tu `.env` existente ni compartas sus contraseñas para diagnosticarlo.

La interfaz web está en `http://127.0.0.1:8000/`. No requiere Node.js ni un proceso de frontend separado.

Para detener la API, usa `Ctrl+C`. Para detener PostgreSQL conservando los datos, ejecuta `docker compose down` (no agregues `-v` salvo que quieras eliminar el volumen local).

## Entrega con datos de demostración

Consulta la [guía de evaluación](docs/18-evaluacion-entrega.md) para preparar 20 bienes, 5 unidades prestadas, 5 docentes y 2 administrativos de demostración.

Para Classroom puedes usar la [guía de datos demo](docs/datos-demo.md), con pasos
para Linux y Windows 11, cuentas de prueba y un recorrido de evaluación.
`python -m app.cargar_demo` carga datos ficticios solo en una base vacía y únicamente
en desarrollo; no se ejecuta automáticamente ni sobrescribe datos existentes.
El archivo `docker-compose.demo.yml` permite una instalación separada en el puerto
5434 y la guía sirve la interfaz en el 8001, sin cambiar tu `.env` ni el Compose normal.
No ejecutes `bootstrap_admin` en esa instalación: el cargador ya crea el administrador.

### Evaluación con el padrón del curso

Crea una base **local, vacía y separada** con nombre `epcc_eval_*`. Guarda el
padrón en `data/alumnos.csv` en UTF-8. Ese archivo está excluido de Git.
Usa códigos y nombres de prueba autorizados. El importador deriva documentos,
CUI y correos ficticios en lugar de pedir datos sensibles.

```csv
codigo_estudiante,nombres,apellidos,semestre
CURSO001,Estudiante Uno,Prueba,8
```

Con el entorno virtual activo, ejecuta desde la raíz:

```bash
docker compose -f docker-compose.demo.yml up -d db
docker compose -f docker-compose.demo.yml exec -T db createdb -U epcc_demo epcc_eval_examen
export APP_ENV=development
export DATABASE_URL=postgresql+psycopg://epcc_demo:epcc_demo@127.0.0.1:5434/epcc_eval_examen
export EPCC_DEMO_PASSWORD='EPCC-Solo-Demo-Cambiar-2026'
python -m scripts.seed_demo
python -m uvicorn app.main:app --port 8002
```

Puedes indicar otra ubicación con `python -m scripts.seed_demo --csv ruta.csv`.
El comando carga las filas del CSV junto con las cuentas de referencia, cinco docentes,
dos administrativos, 20 unidades y cinco préstamos abiertos. Repetir el mismo
padrón sobre la demo intacta conserva los registros y sus claves. Para un padrón
distinto usa otra base vacía. Las cuentas del CSV usan la clave de entorno y los
usuarios `clase_...` se pueden consultar en Usuarios o en la tabla `cuenta`.
Las cuentas de referencia conservan las claves públicas de la
[guía de datos demo](docs/datos-demo.md). Todas se guardan con Argon2id.

### Verificación del frontend

El sistema se ejecuta con FastAPI. Usa Node.js y npm para verificar y copiar los
recursos estáticos a `dist/`. Los comandos no requieren instalar paquetes.

```bash
npm run lint
npm run build
```

## Estructura

```text
app/
  api/               Rutas HTTP por módulo, reunidas en rutas.py
  application/       Casos de uso por módulo y esquemas de entrada/salida
  core/              Seguridad, configuración y reglas transversales
  infrastructure/    Modelos ORM por dominio y sesiones en base_datos.py
  main.py            Construcción de la aplicación FastAPI
  bootstrap_admin.py Alta interactiva del primer administrador
frontend/            index.html, aplicacion.js y un módulo JS por pantalla
migrations/          Revisiones de instalaciones históricas
tests/               Pruebas de conexión, permisos y recorridos funcionales
docs/                Guías vigentes, diagramas y referencias históricas
  historico/          Planeación, incrementos y revisiones anteriores
.vscode/             Preferencias para ocultar artefactos locales del explorador
```

El [índice de documentación](docs/README.md) ubica las guías vigentes y los documentos de etapas anteriores. La documentación personal y los entregables locales se guardan en la carpeta hermana `Sistema_Prestamos_EPCC_material_local/`.

El navegador envía los formularios por HTTP a FastAPI en el mismo origen. La ruta valida los datos y los permisos, delega el caso de uso y comparte su sesión SQLAlchemy. PostgreSQL guarda la operación con su auditoría en una sola transacción. Los alias de `app/application/esquemas.py` enlazan campos públicos como `starts_at` con nombres de Python como `inicio`; los modelos conservan las columnas físicas, como `fecha_reserva`.

Para entender el código, comienza por [conexión y flujo del aplicativo](docs/11-conexion-y-flujo.md): explica el arranque, las sesiones, las transacciones y el recorrido de un formulario hasta PostgreSQL.

## Verificación

```bash
source .venv/bin/activate
pytest
ruff check app tests
ruff format --check app tests
mypy app
```

Sin `EPCC_TEST_POSTGRES_URL`, la suite utiliza SQLite en memoria y omite los dos casos de concurrencia que requieren PostgreSQL. Para ejecutarlos o correr la suite completa con PostgreSQL, configura esa variable con una base **temporal y vacía** cuyo nombre empiece por `epcc_test_`. Las pruebas crean y retiran sus propias tablas en esa base. Consulta el [flujo de integración](.github/workflows/validacion.yml) para ver un ejemplo aislado. La suite no requiere Node.js ni un navegador.

## Documentación

- [Auditoría y cambios de interfaz](docs/ux-audit.md)
- [Lista de verificación de la evaluación](docs/checklist-evaluacion.md)
- [Guía paso a paso por rol](docs/guia-funcionamiento.md)
- [Reglas implementadas de préstamo](docs/politicas-sistema.md)
- [Capturas de las pantallas](docs/capturas/README.md)


Para presentar el sistema, abre la [guía del tercer examen](docs/20-guia-entrega-examen-final.md). Comienza por [políticas y guía de uso](docs/13-politicas-y-guia-de-uso.md) o por el [índice de documentación](docs/README.md). Los planes básicos y documentos de incrementos anteriores se conservan como referencias históricas, no como descripción de funciones pendientes actuales.

## Créditos de interfaz

Diseño original para Préstamos EPCC. La marca tipográfica identifica el proyecto.
No se incorporaron plantillas de shadcn-admin o Tabler. Los iconos se sirven
localmente desde `frontend/icons/` y proceden de
[Lucide Static 0.468.0](https://www.npmjs.com/package/lucide-static/v/0.468.0).
Se conserva el [aviso de licencia incluido en el paquete](frontend/icons/LICENSE).
El rediseño no requiere instalar bibliotecas de frontend.

[Inventario de pantallas](docs/rediseno-inventario.md) ·
[Dirección visual](docs/rediseno-notas.md) ·
[Verificación de paridad](docs/paridad-funcional.md) ·
[Comparación antes y después](docs/capturas/rediseno.md)
