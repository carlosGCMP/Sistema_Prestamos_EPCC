# Revisión funcional de la rama de consolidación

**Versión revisada** `feat/consolidacion-sistema` · `bcb7516`
**Fecha** 27 de noviembre de 2026 · America/Lima

Se revisaron las pantallas de administración y los casos de uso de Usuarios, Catálogo e Inventario, Reservas, Préstamos, Políticas, Vinculación Académica, Reportes y Sanciones. La revisión usó la demo con datos ficticios y una base PostgreSQL temporal para probar cambios de estado. El alcance de esta entrega es el diagnóstico y las correcciones propuestas.

Este documento conserva el diagnóstico de `bcb7516`. La entrega posterior cambió la presentación del caso RES-01. El alcance confirmado comprende los ocho módulos operativos. Consulta la [guía del examen](../20-guia-entrega-examen-final.md).

## Hallazgo principal · Una reserva llega al inicio sin confirmación

**La solicitud pierde la posibilidad de confirmarse y permanece guardada como `PENDIENTE`.** La pantalla la muestra como **Inicio pasado sin revisar**. Se comprobó la diferencia con una cancelación en la respuesta de la API, en la auditoría y en la vista de administración.

| Momento o acción | Comportamiento verificado |
| --- | --- |
| Una solicitud pendiente llega a la hora de inicio | Cambia su fase operativa a `SIN_REVISION`. El estado guardado sigue en `PENDIENTE` y el motivo queda vacío. |
| El administrador intenta confirmar a la hora exacta | La API responde `409` con «La reserva debe confirmarse antes de su inicio». La auditoría conserva la solicitud original. |
| El administrador actualiza la pantalla | Desaparecen **Confirmar** y **Rechazar**. La fila muestra **Cancelar** como única acción. La API sí permite rechazar con motivo después del inicio. |
| El estudiante vuelve a su solicitud | Ve **Inicio pasado sin revisar** y pierde las acciones. Para pedir otro turno tiene que crear una nueva solicitud. |
| Una reserva confirmada llega al fin sin entrega | Se muestra como **Terminada sin entrega** (`SIN_ENTREGA`). El préstamo exige que la entrega ocurra en el intervalo aprobado. |

El problema se nota cuando administración se retrasa unos minutos. Aunque reste parte del turno, el solicitante pierde la oportunidad de usar el bien y administración queda orientada a registrar una cancelación manual. El historial puede terminar atribuyendo a una cancelación un caso que se originó por falta de revisión. Una solicitud pendiente tampoco bloquea la unidad. La disponibilidad se revalida al confirmar.

**Corrección propuesta**

1. Mantener la exigencia de aprobación previa mientras rija la regla actual. Mostrar el plazo de confirmación antes de enviar la solicitud y ordenar la bandeja por las solicitudes que empiezan primero.
2. Al vencer el plazo, presentar **Vencida sin revisión** con un motivo del sistema. Mostrar al titular **Solicitar otro horario** y a administración las acciones de cierre y reprogramación que se acuerden. Mantener visibles la fecha original y el actor que decide.
3. Si el equipo decide permitir confirmación tardía, fijar una tolerancia explícita. Al confirmar, revalidar cupo, política, disponibilidad y horario restante. Conservar el inicio solicitado y registrar el inicio efectivo para evitar una aprobación retroactiva.
4. Probar un minuto antes, a la hora exacta y un minuto después. Verificar la misma clasificación en Reservas, Préstamos y Reportes, incluida una confirmada que termina sin entrega.

Referencias actuales: [decisión de reserva](../../app/application/reservas.py), [clasificación horaria](../../app/core/reglas.py), [acciones del administrador en pantalla](../../frontend/reservas.js) y [clasificación en Reportes](../../app/application/reportes.py).

## Inconsistencias por módulo

**Prioridad alta** afecta la continuidad de un préstamo o la disponibilidad de un bien. **Prioridad media** afecta decisiones, seguimiento o comprensión del estado. La columna de evidencia distingue las pruebas ejecutadas de los hallazgos de lectura del código.

| ID | Módulo y prioridad | Hallazgo e impacto | Evidencia |
| --- | --- | --- | --- |
| RES-01 | Reservas · Alta | Al llegar el inicio sin decisión, la solicitud pierde la confirmación y la pantalla solo ofrece cancelarla. La API todavía permite rechazarla con motivo. | Navegador, API y auditoría |
| USR-01 | Usuarios, Reservas e Inventario · Alta | Si se desactiva al titular con una reserva confirmada ya en curso, la reserva queda confirmada. Préstamos rechaza la entrega por persona inactiva e Inventario rechaza pasar el ejemplar a mantenimiento hasta resolver esa reserva. | API |
| PRE-01 | Préstamos · Alta | La pantalla registra la devolución con la hora actual. Si el encargado registra después del cierre una devolución que sí ocurrió en jornada, la pantalla devuelve error de horario. La API acepta la fecha efectiva si se suministra y cumple las reglas. | API y formulario |
| INV-01 | Catálogo e Inventario · Media | Una política que deniega el tipo devuelve una búsqueda vacía y la interfaz sugiere probar otro horario. Enviar el mismo pedido a la API devuelve la causa precisa. El usuario puede cambiar fechas sin resolver el problema. | API y código de interfaz |
| POL-01 | Políticas · Media | Una versión programada bloquea cualquier publicación con inicio anterior, incluida una corrección inmediata. La pantalla ofrece publicar versiones y consultar el historial. Hace falta una forma de resolver una programación errónea. | API y código |
| SAN-01 | Sanciones y Reservas · Media | Una sanción de bloqueo impide nuevas solicitudes, pero una solicitud que ya estaba pendiente puede confirmarse después de activar el bloqueo. El alcance frente a las pendientes requiere una decisión de negocio. | API |
| ACA-01 | Vinculación Académica · Media | Guardar la situación de un período anterior reemplaza el único resumen del estudiante, incluso si ya se registró un período más reciente. Las matrículas se guardan aparte. La pantalla rotula la situación como «Última situación registrada», que corresponde al último guardado. | API |
| REP-01 | Reportes · Media | El formulario permite enviar solo fechas. La API exige además una persona o una unidad y devuelve `422`. El mensaje aparece recién tras consultar. | Navegador y API |
| USR-02 | Usuarios · Media | Una cuenta activa puede iniciar sesión con fecha de fin de vinculación pasada. Conviene aclarar si la fecha es informativa o debe limitar el acceso. | API |
| LIS-01 | Reservas, Préstamos y Sanciones · Media | Las listas tienen topes sin navegación completa. La bandeja de Préstamos calcula «por recibir» y «atrasados» sobre los 100 devueltos por la lista, que se ordena por registro reciente. Con más operaciones, un préstamo abierto antiguo podría quedar fuera de la tabla y del contador. | Lectura de código |

### Cómo verificar y corregir cada hallazgo

- **USR-01 · Baja durante el turno.** Confirmar una reserva y desactivar al titular una vez iniciado el intervalo, sin registrar entrega. Se comprobó que la entrega y el cambio a mantenimiento devuelven `409`. Dar al administrador una opción de cancelación con motivo desde la alerta o resolver la reserva pendiente de entrega dentro de la baja. Los préstamos ya entregados deben seguir disponibles para devolución. [Baja y cancelación de futuras](../../app/application/usuarios.py#L99) · [Entrega](../../app/application/prestamos.py#L41) · [Cambio de estado](../../app/application/catalogo.py#L123).
- **PRE-01 · Devolución registrada más tarde.** A las 18:30 de Lima se simuló el registro de un bien devuelto a las 11:00. La solicitud sin hora efectiva obtuvo `422` y la que incluyó la hora válida obtuvo `200`. Agregar fecha efectiva opcional al formulario y auditar quién registra, cuándo lo registra y cuándo recibió el bien. Mantener validaciones de fecha futura, anterior a la entrega y fuera del horario autorizado. [Formulario actual](../../frontend/prestamos.js) · [Validación de devolución](../../app/application/prestamos.py).
- **INV-01 · Razón de una búsqueda sin resultados.** Publicar una política que deniegue un tipo y buscar por el código exacto de un ejemplar de ese tipo. La búsqueda respondió `200 []` y la solicitud directa devolvió `403` por la política. Mostrar causas útiles como política, cupo, mantenimiento, préstamo abierto o cruce. Mantener un mensaje agregado cuando existan varias causas o varios ejemplares. [Búsqueda de disponibilidad](../../app/application/catalogo.py) · [Formulario actual](../../frontend/solicitud-reserva.js).
- **POL-01 · Versión futura y cambio urgente.** Programar una política para dentro de diez días y publicar una segunda versión con inicio inmediato para el mismo rol y tipo. Se obtuvo `409`. Agregar retiro o reprogramación auditada de versiones que todavía no entran en vigor, o permitir insertar una vigencia anterior sin superponer intervalos. Probar que las reservas confirmadas mantienen su versión aprobada. [Publicación y vigencia](../../app/application/politicas.py#L92).
- **SAN-01 · Solicitud pendiente antes de un bloqueo.** Crear una solicitud, aplicar un bloqueo activo al titular y luego confirmar la solicitud. La confirmación obtuvo `200`. Acordar si se protege solo lo ya confirmado o también lo solicitado antes del bloqueo. Si se protegen solo las confirmadas, revalidar el bloqueo al confirmar. Conservar el derecho de devolución y la regla de suspensión del bloqueo por apelación. [Consulta del bloqueo](../../app/application/sanciones.py#L44) · [Solicitud y confirmación](../../app/application/reservas.py#L24).
- **ACA-01 · Períodos fuera de orden.** Guardar primero «Matriculado» en `2026-II` y después «Retirado» en `2026-I`. La consulta devolvió una sola fila con `2026-I`. Si se necesita un historial, usar un registro por estudiante y período. Si el alcance es un resumen único, advertir cuando una edición reemplaza un período posterior y pedir una decisión explícita. [Guardado académico](../../app/application/academico.py#L38).
- **REP-01 · Seguimiento por fechas.** Abrir Reportes, completar únicamente **Desde** y pulsar **Consultar seguimiento**. Se reprodujo el mensaje «Selecciona una persona o una unidad física». Indicar ese requisito antes de consultar o, si administración necesita un consolidado por período, admitir fechas sin persona ni unidad con paginación. [Formulario y envío](../../frontend/reportes.js#L118) · [Validación de filtros](../../app/api/reportes.py#L25).
- **USR-02 · Vigencia de la persona.** Registrar una cuenta con fecha de fin pasada y estado activo. El inicio de sesión devuelve `200`. Decidir si esa fecha describe la vinculación o limita permisos. Si limita acceso, aplicar la regla en inicio de sesión y validación de sesión, y probar reservas en curso y devoluciones. [Inicio de sesión](../../app/api/usuarios.py) · [Validación de sesión](../../app/core/seguridad.py).
- **LIS-01 · Bandejas con datos históricos.** Priorizar en el servidor pendientes próximas, entregas en curso y préstamos aún abiertos. Aplicar filtros antes de paginar y devolver totales independientes de la página para las colas de trabajo. Probar con más de 100 préstamos y un atraso anterior a las 100 altas recientes. [Lista de préstamos](../../app/api/prestamos.py) · [Contador en pantalla](../../frontend/prestamos.js) · [Lista de reservas](../../app/api/reservas.py) · [Límite de sanciones](../../app/application/sanciones.py).

## Funcionamiento comprobado

| Área | Resultado |
| --- | --- |
| Usuarios | Inicio de sesión, permisos, búsqueda, edición, cambio de rol y protección del último administrador cubiertos por la suite. |
| Catálogo e Inventario | Probados el alta de ficha y unidad, la reversión por código duplicado, la consulta por nombre o código y los cambios de estado. |
| Reservas | Probados horario de Lima, fines de semana, cruces, cupo y acceso por rol. PostgreSQL confirma solo una de dos solicitudes cruzadas decididas simultáneamente. |
| Préstamos | Probadas entrega desde una reserva vigente, devolución y doble operación concurrente. Un vencimiento conserva la unidad ocupada. |
| Políticas | Probados límites de tres días para estudiantes y siete para docentes, vigencias por rol y tipo, y conservación de la versión de una reserva confirmada. |
| Vinculación Académica | Probados permisos, período registrado, prevención de matrícula duplicada y preservación de créditos al actualizar solo la situación. |
| Reportes | Probados acceso administrativo, totales, estados y seguimiento. En navegador se observaron las fases «Inicio pasado sin revisar» y «Terminada sin entrega» en sus pantallas correspondientes. |
| Sanciones | Probados advertencia, bloqueo de nuevas solicitudes, apelación, resolución y devolución durante un bloqueo. |
| Infraestructura | Pasaron arranque, registro de modelos y validación del esquema. Los tres commits incorporados reorganizan los modelos y agregan SQL para Bien y Préstamo. |

**Evidencia técnica.** La suite del repositorio pasó 158 pruebas en el modo predeterminado y dejó 2 casos de concurrencia para PostgreSQL. La ejecución con PostgreSQL habilitado pasó **169 pruebas** en total, con 160 del repositorio y 9 casos dirigidos de esta revisión. Los casos dirigidos comprobaron el comportamiento descrito, incluidos los hallazgos. Ruff, verificación de formato y mypy pasaron. En el navegador se recorrieron los ocho módulos y se reprodujeron el estado sin revisión y el filtro de Reportes. Las pruebas mutantes se ejecutaron en una base temporal.

## Orden recomendado para consolidar la aplicación

1. **Cerrar el flujo de reservas vencidas.** Definir qué ve cada rol, qué decisión queda disponible y cuándo se libera o reprograma un turno. Probar juntos Reservas, Inventario, Préstamos y Reportes.
2. **Resolver las operaciones bloqueadas.** Atender la baja de un titular con un turno en curso y permitir documentar devoluciones registradas después de la hora efectiva.
3. **Alinear las políticas con las pantallas.** Explicar por qué un bien no es elegible y establecer el efecto de las sanciones sobre solicitudes pendientes. Permitir corregir una vigencia programada con auditoría.
4. **Mejorar el seguimiento.** Dar prioridad a las colas de trabajo, paginar historiales y aclarar si Vinculación Académica mantiene un resumen o un historial por período.
5. **Validar con el equipo.** Repetir los casos límite como administrador, estudiante y docente. Registrar el resultado para los ocho módulos de evaluación.
