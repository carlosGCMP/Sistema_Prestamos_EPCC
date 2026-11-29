# Guía de entrega del examen final

**Grupo 04 · Sistema de Préstamos EPCC**

**Fecha de revisión** 29 de noviembre de 2026 · Lima

**Rama de entrega** `feat/consolidacion-sistema`

## Revisión del código actualizado

El pull de consolidación confirmó que la copia local coincide con GitHub. Frente al paquete anterior (`4164c72`), la rama incorpora tres commits:

| Commit | Cambio |
| --- | --- |
| `a713a21` | Separa los modelos de datos por dominio e incorpora los archivos SQL de Bien y Préstamo. |
| `cca9441` | Ajusta el módulo de conexión y amplía las pruebas de arranque y sesiones. |
| `bcb7516` | Reordena los modelos y añade pruebas de sus importaciones y del registro compartido del esquema. |

En `feat/union_01` apareció `71e047e`, que añade un comentario a una función del frontend. La rama de entrega sigue siendo consolidación. La [revisión funcional](19-revision-funcional-consolidacion.md) conserva el diagnóstico del commit anterior. El cierre del examen ajusta Reservas y Reportes para orientar al usuario cuando vence una solicitud sin revisión.

La demo arrancó con PostgreSQL en el puerto 8002 y respondieron las consultas de Usuarios, Inventario, Reservas, Préstamos, Políticas, Académico, Sanciones y Reportes. Pasaron **161 pruebas con PostgreSQL habilitado**, Ruff, la verificación de formato y mypy. La [validación de GitHub Actions](https://github.com/carlosGCMP/Sistema_Prestamos_EPCC/actions/runs/45964796268) de `bcb7516` terminó correctamente.

## Requisitos y evidencia para la entrega

| Requisito | Estado verificado | Evidencia para presentar |
| --- | --- | --- |
| Todos los módulos completos | El alcance confirmado comprende los ocho módulos operativos. | Ensayar cada recorrido desde la interfaz y mostrar sus validaciones. |
| Todos los alumnos de la clase registrados | Se verificaron 49 de 49 alumnos por nombre y apellidos, todos con cuenta activa. Hay dos alumnos ficticios adicionales. | Presentar el conteo agregado. Los CUI, códigos, documentos y correos de los 49 alumnos son de prueba. |
| Por lo menos 5 docentes y 2 administrativos | Hay 5 docentes y 2 administrativos ficticios. Uno tiene atribución de administrador. | Mostrar el conteo por rol y distinguir el rol administrativo del permiso para operar. Verificar las cuentas de la base que se vaya a presentar. |
| Al menos 20 artículos | Hay 20 fichas, 20 unidades físicas y 15 disponibles en la demo. | Mostrar el total en Reportes y algunos ejemplares identificados por código en Inventario. |
| 5 artículos prestados | Hay 5 unidades en estado **Prestada**, ligadas a 5 préstamos abiertos. En la demo actual los cinco figuran vencidos. | Mostrar Inventario y Préstamos. Si la rúbrica pide préstamos dentro de plazo, preparar y verificar los cinco justo antes del examen. |
| Todos los integrantes conocen el sistema | El ensayo individual queda pendiente de registro. | Cada integrante realiza el circuito, explica las reglas y ubica los módulos en el código. Anotar nombre, fecha y resultado. |
| Informe del sistema | El PDF de entrega identifica el commit empacado y presenta el alcance de ocho módulos. | Mostrar el modelo de datos por dominio, la arquitectura y la evidencia de la base que se presentará. |
| Actividades de cada integrante | Existe un PDF basado en commits de referencia. Requiere validar el listado y las tareas fuera de Git. | Cada integrante confirma su nombre, contribuciones, evidencia y período. Incluir un commit, archivo o artefacto de respaldo por actividad cuando exista. |

## Preparar la base y ensayar

1. Elegir la base que se mostrará. La [demo de evaluación](http://127.0.0.1:8002/) usa datos ficticios. La [guía técnica de evaluación](18-evaluacion-entrega.md#preparar-la-base-de-evaluación) explica cómo preparar una base de demostración separada y volver a contar los registros.
2. Verificar que la base elegida sea la que contiene los 49 alumnos. Presentar evidencia agregada y mantener los datos personales fuera del repositorio y del código comprimido.
3. Confirmar en la misma base los roles, las unidades y los préstamos. El vencimiento aumenta el atraso y conserva la unidad como prestada hasta su devolución. Si se requieren cinco préstamos sin vencer, hacer el ensayo en jornada y validar la columna de vencimiento antes de presentar.
4. Ensayar un caso con un bien disponible. Entrar como estudiante, buscar por código e intervalo, revisar la política y solicitar. Entrar como administrador y confirmar antes del inicio. Durante el turno, registrar la entrega y la devolución. Verificar la unidad y su historial en Reportes. Usar un ejemplar distinto de los cinco reservados para mostrar el requisito.
5. Ensayar un caso alternativo. Mostrar un cruce, un horario inhábil o una devolución inválida y explicar por qué se rechaza. En una solicitud que llega al inicio sin aprobación, mostrar la fase **Vencida sin revisión**. Mostrar cómo el titular puede pedir otro horario y cómo el administrador puede rechazar con motivo.
6. Completar el recorrido de los demás módulos. Buscar una cuenta, mostrar una política por rol y tipo, consultar una matrícula, explicar una sanción y su apelación, y localizar el historial de una unidad. Cada persona del grupo debe poder repetirlo.

Para preparar los turnos, considera el horario de lunes a viernes, de 09:00 a 18:00, hora de Lima, y el inicio y fin de cada reserva. Para el detalle del circuito y las reglas, consulta el [modelo, políticas y arquitectura](18-evaluacion-entrega.md).

## Armar los tres archivos

### 1. Código comprimido

Generar el ZIP desde el commit elegido de consolidación. Incluir fuentes, SQL, configuración de ejemplo, documentación y pruebas. Usar solo archivos versionados para que el paquete sea reproducible.

Desde la raíz del repositorio de consolidación:

```bash
git status -sb
git rev-parse --short HEAD
git archive --format=zip --prefix=Sistema_Prestamos_EPCC/ \
  --output=../Grupo04_Codigo_EPCC_Final.zip HEAD
unzip -tq ../Grupo04_Codigo_EPCC_Final.zip
```

Probar la instalación desde una extracción nueva. El ZIP anterior quedó generado en `4164c72`; regenerarlo para incluir la modularización.

### 2. Informe del sistema en PDF

- Portada o encabezado académico con grupo, integrantes validados, curso, fecha y commit evaluado.
- Objetivo, roles, alcance de módulos y reglas que condicionan el préstamo.
- Modelo de dominio legible con Persona, Cuenta, Unidad, Reserva, Préstamo, Devolución, Política y Sanción. Indicar qué contextos operan en la entrega.
- Arquitectura desde el formulario HTML y JavaScript hasta FastAPI, casos de uso, sesión SQLAlchemy y PostgreSQL. Explicar qué cambios quedan juntos en la confirmación, entrega y devolución.
- Explicación por módulo con un flujo y sus validaciones principales. Incluir evidencia agregada de usuarios, bienes, préstamos y pruebas con la versión final.

### 3. Actividades del equipo en PDF

Usar una fila por actividad con integrante, fecha o período, tarea, resultado y evidencia. Incluir diseño, implementación, documentación, pruebas y coordinación según corresponda. Identificar las tareas compartidas y pedir a cada integrante que confirme su registro. Añadir el resultado de su ensayo de funcionamiento.

Antes de subir los tres archivos, verificar que abren correctamente, que los dos PDF identifican la misma versión que el ZIP y que las cantidades declaradas coinciden con la base que se demostrará.
