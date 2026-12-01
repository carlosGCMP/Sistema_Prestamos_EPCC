# Verificación del frontend para el examen final

**Versión** `feat/consolidacion-sistema` · `247a8a7`
**Fecha** 29 de noviembre de 2026 · hora de Lima

Se probó el navegador integrado con una base PostgreSQL independiente y datos ficticios. Se usaron las vistas de administrador, estudiante y docente. Para verificar la entrega y devolución en jornada se utilizó un reloj controlado exclusivamente en el servidor de pruebas de préstamos. La base principal de evaluación conserva los 49 registros importados y los 5 bienes prestados.

## Recorridos verificados

| Módulo | Prueba de interfaz | Resultado |
| --- | --- | --- |
| Usuarios | Inicio de sesión inválido y válido, alta de estudiante de octavo semestre, búsqueda por identificador, edición, cierre de sesión y desactivación del estudiante. | La baja mostró confirmación. La reserva futura de prueba quedó cancelada con el motivo «Cuenta desactivada». |
| Catálogo e Inventario | Registrar un proyector con cuatro campos, buscar por código y cambiar a mantenimiento y de vuelta a disponible. | El bien `UAT-FRONT-01` quedó disponible y apareció en la búsqueda de Reservas. |
| Reservas | Rechazar un intervalo en domingo, buscar un horario hábil, seleccionar unidad, ver la política, enviar solicitud y confirmar como administrador. | El domingo se rechazó con el mensaje de horario. La solicitud hábil pasó de pendiente a confirmada. El acceso a entrega preseleccionó otra reserva vigente preparada para la prueba. |
| Préstamos | Abrir la entrega desde Reservas, comprobar la reserva y la fecha límite prellenadas, registrar entrega y devolución. | La devolución cerró el préstamo y el cambio apareció en Reportes. Se detectó el problema de teclado descrito abajo. |
| Políticas | Publicar una versión para estudiantes y proyectores con duración de dos días. | Se mostró como versión vigente. Al elegir un proyector en Reservas, el alumno vio el límite actualizado. |
| Vinculación Académica | Elegir al alumno de prueba y registrar la matrícula y su situación. Intentar repetir la matrícula. | La matrícula quedó registrada. La segunda solicitud mostró que ya existía en ese período. |
| Reportes | Consultar el seguimiento por código y localizar el préstamo devuelto. Enviar únicamente una fecha. | El historial mostró una reserva y un préstamo devuelto. Con fecha sola, el formulario devolvió el mensaje descrito abajo. |
| Sanciones | Registrar un bloqueo desde un préstamo, intentar buscar disponibilidad como docente, apelar y resolver como administrador. | La búsqueda quedó bloqueada. La apelación pasó a `APELADA` y la resolución a `ANULADA`. |

El menú del estudiante ocultó **Usuarios**, **Vinculación Académica** y **Reportes**. La verificación de sintaxis pasó para todos los archivos JavaScript. El navegador no registró excepciones de JavaScript durante los recorridos observados.

## Móvil y teclado

Las ocho vistas abrieron con anchos de **390 px** y **320 px**. Las tablas más anchas conservaron el desplazamiento horizontal dentro de su contenedor y la página completa quedó dentro del ancho disponible.

| Prioridad | Hallazgo | Prueba y mejora propuesta |
| --- | --- | --- |
| Alta | El diálogo **Registrar devolución** deja el foco en la tabla de fondo. | Abrir el diálogo deja el foco en **Devolver**. Al pulsar Tab, el foco pasa a **Registrar sanción**, detrás del diálogo. Usar un diálogo nativo o controlar foco inicial, navegación interna y retorno al botón de apertura. Revisar los demás diálogos implementados con el mismo patrón. |
| Media | Las acciones de fila requieren desplazamiento lateral en móvil. | A 390 px, el contenedor de Préstamos medía 324 px y su tabla 984 px. En Reservas, 324 px frente a 886 px. Priorizar código, estado y acción en vistas compactas o fijar la columna de acciones. |
| Media | Reportes permite enviar únicamente fechas aunque se exige persona o ejemplar. | Al completar solo **Desde**, aparece «Selecciona una persona o una unidad física» después del envío. Indicar ese requisito junto al filtro y validar antes de consultar. |
| Media | El formulario de devolución carece de un campo para la hora efectiva. | La API dispone de `returned_at`, pero la interfaz registra con la hora del envío. Este caso se reprodujo en la [revisión funcional anterior](19-revision-funcional-consolidacion.md). Permitir indicar la fecha y hora efectiva cuando se registra más tarde. |

**Conclusión para el examen.** El recorrido principal funciona con los controles del navegador y quedó verificado en los ocho módulos. La mejora más urgente para una segunda pasada es la navegación por teclado en los diálogos. La prueba cubrió escritorio y dos anchos estrechos en el navegador integrado.

## Revisión y corrección de formularios

Se cotejaron los formularios de los ocho módulos con sus rutas y validaciones. La revisión posterior se ejecutó con otra base aislada.

| Módulo | Ajuste o estado |
| --- | --- |
| Usuarios | El cambio de rol exige los datos del perfil destino. Al confirmar una baja, el foco inicial queda en Cancelar. |
| Inventario | Se conservan los cuatro campos del alta y las validaciones de código y estado de la unidad verificadas en el recorrido anterior. |
| Reservas | Se informa cómo seleccionar una unidad y se distinguen las posibles causas de una búsqueda vacía. El rechazo exige un motivo que contenga texto. |
| Préstamos | Se añadió la fecha y hora efectiva de recepción. El servidor comprueba el horario y la relación con la entrega. Los errores aparecen dentro del diálogo y permiten corregir los datos. |
| Políticas | Se revisaron los límites por rol y el intervalo de vigencia. La posibilidad de corregir una versión programada sigue como decisión de negocio. |
| Vinculación Académica | El nombre del período se depura antes de guardar. Se aclara que hay un resumen de situación y un historial de matrículas. |
| Reportes | El formulario pide persona o ejemplar antes de consultar. Valida las fechas invertidas y enfoca el campo que corresponde. |
| Sanciones | Se desactiva el alta en ausencia de préstamos seleccionables. El alcance de un bloqueo sobre una solicitud previa sigue como decisión de negocio. |

Se sustituyeron los diálogos de confirmación, motivo, devolución y detalle por diálogos nativos. En navegador se verificaron foco inicial, Tab y cierre con Escape en la devolución. También se comprobó que el foco vuelve al botón de apertura, la baja se puede cancelar, el rechazo de reservas requiere un motivo, y una devolución ocurrida en horario hábil se puede registrar posteriormente con su hora efectiva. Pasaron 161 pruebas con PostgreSQL habilitado.
