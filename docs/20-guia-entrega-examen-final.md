# Guía de entrega del tercer examen

Grupo 04 · Sistema de Préstamos EPCC · Rama `feat/consolidacion-sistema`

## Alcance que se presenta

La versión actual expone Usuarios, Catálogo e Inventario, Reservas, Préstamos, Reportes y Sanciones. El commit 0b18909 retiró las vistas de Políticas y Vinculación Académica. Confirma este cambio con la rúbrica antes de reemplazar la entrega de ocho módulos. El flujo principal es solicitar, confirmar, entregar y devolver.
Los [flujos técnicos](22-funcionamiento-completo.md) y la [guía de reglas](13-politicas-y-guia-de-uso.md)
describen las acciones y las validaciones de cada módulo.

## Base para la demostración

El 1 de diciembre de 2026 se contrastó el padrón del curso con la base local
`epcc_evaluacion`. Presenta los conteos agregados y muestra los datos desde la interfaz.

| Requisito | Evidencia en la base de evaluación |
| --- | --- |
| Todos los alumnos de la clase registrados | 49 de 49 coincidencias por nombre y apellidos, con cuenta activa. Hay 51 estudiantes activos en total, incluidos dos de demostración adicionales. |
| Al menos 5 docentes y 2 administrativos | 5 docentes y 2 administrativos activos. La atribución administrativa se controla en la cuenta. |
| Al menos 20 artículos | 20 fichas y 20 unidades físicas: 15 disponibles y 5 prestadas. |
| Al menos 5 artículos prestados | 5 unidades prestadas vinculadas a 5 préstamos abiertos. Los cinco estaban vencidos al verificar. El vencimiento conserva la unidad prestada hasta su devolución. |

Para abrir la base existente desde la carpeta de consolidación, con Docker y el
entorno Python preparados, ejecuta:

```bash
docker compose -f docker-compose.demo.yml up -d db
export DATABASE_URL='postgresql+psycopg://epcc_demo:epcc_demo@127.0.0.1:5434/epcc_evaluacion'
python -m uvicorn app.main:app --host 127.0.0.1 --port 8002
```

Abre [la aplicación de evaluación](http://127.0.0.1:8002/). La base de evaluación reside
en el volumen local de PostgreSQL. Para una instalación nueva, la
[guía de preparación](18-evaluacion-entrega.md#preparar-la-base-de-evaluación)
explica cómo crear esa base y usar datos ficticios de ejemplo. El padrón del aula se
contrasta y se carga aparte. Las cuentas públicas de prueba están en la
[guía de la demo](datos-demo.md#entrar-a-la-plataforma).

## Ensayo de los seis módulos

1. Entra como estudiante y usa un ejemplar disponible que no forme parte de los cinco prestados.
2. Consulta su política y elige un turno válido. Solicita con la anticipación indicada por la pantalla.
3. Entra como administrador y confirma antes de la hora de inicio. Durante el turno, registra la entrega y la devolución.
4. Abre Reportes por usuario y por ejemplar. Comprueba que coincidan el historial y el estado de la unidad.
5. Muestra un cruce, una solicitud fuera de horario o una reserva vencida sin revisión. Explica el criterio y la acción que se ofrece.
6. Muestra el alta o consulta de un perfil y una sanción con apelación.
7. Registra el ensayo de cada integrante con su nombre, fecha y resultado.

La atención es de lunes a viernes de 09:00 a 18:00, hora de Lima. Los recorridos de
escritura también se validan en una base temporal mediante las pruebas automatizadas.

## Archivos que se entregan

1. **Código comprimido.** Genera el ZIP desde el commit evaluado y prueba que se extraiga.
2. **Informe del sistema.** Incluye el modelo, los módulos vigentes, las reglas de reserva y evidencia agregada.
3. **Actividades del equipo.** Incluye quién hizo cada actividad y la evidencia correspondiente. Cada integrante confirma el registro y su ensayo.

```bash
git status -sb
git rev-parse --short HEAD
git archive --format=zip --prefix=Sistema_Prestamos_EPCC/ \
  --output=../Grupo04_Codigo_EPCC.zip HEAD
unzip -tq ../Grupo04_Codigo_EPCC.zip
```

Comprueba que los tres archivos corresponden al mismo commit y conserva el padrón y
las credenciales de uso real fuera del ZIP.
