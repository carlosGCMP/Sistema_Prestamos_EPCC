# Propuesta de consolidación del Sistema de Préstamos EPCC

**Estado:** diagnóstico y propuestas del punto de partida. Consulta la [implementación de la rama y sus pruebas](../17-consolidacion-implementada.md).

**Referencia:** rama `feat/union_01`, commit publicado `de4c820` y cambios locales de horario y separación de módulos revisados el 18 de noviembre de 2026.

## Objetivo y alcance

Consolidar el recorrido **buscar un bien → solicitar una reserva → confirmar → entregar → devolver → consultar el historial y los indicadores**. El solicitante debe poder reconocer qué está disponible, qué regla se le aplica y qué sigue después de pedir un bien. El encargado debe poder localizar una persona o un ejemplar y resolver la operación pendiente desde su contexto.

Se propone conservar Python, FastAPI, SQLAlchemy, PostgreSQL y HTML, CSS y JavaScript nativo. El mayor rediseño sería el de **Buscar bienes** y la **Bandeja del encargado**. Los cambios de esquema se justifican por necesidades confirmadas, como gestionar varios ejemplares por ficha o consultar un historial académico por periodo. Las multas, sanciones, garantías, renovaciones y la sincronización con sistemas externos quedan para una etapa con requisitos aprobados.

## Punto de partida verificado

| Área | Estado actual |
|---|---|
| Usuarios | Alta, consulta y desactivación. El rol personal y la atribución administrativa son distintos. No hay edición de rol expuesta. |
| Inventario | Alta y consulta de tipo, categoría, ficha y unidad mediante formularios separados. Una ficha admite una unidad en el esquema actual. |
| Reservas | Solicitud, confirmación, rechazo y cancelación. La confirmación comprueba disponibilidad, cruces y cupo. |
| Préstamos | Entrega desde reserva confirmada, consulta y devolución. Un préstamo vencido sigue ocupando la unidad. |
| Políticas | Versiones por rol y tipo de bien. La selección usa la fecha de inicio solicitada. |
| Académico | Registro manual de periodos, resumen actual del estudiante y matrículas por periodo. |
| Reportes | Resumen administrativo de solo consulta con seis totales y tres grupos por estado. La importación CSV fue retirada de la versión actual. |

En la revisión amplia, el commit publicado pasó **125 pruebas**. El espacio de trabajo local pasó **122 y falló 10**, todas ligadas a la demo cuando sus fechas quedan fuera del horario laboral. En una revisión posterior pasaron **62 pruebas seleccionadas** de los flujos principales. Esos resultados corresponden a ejecuciones distintas. Las pruebas actuales de API usan principalmente SQLite aislado. Queda pendiente repetir la aceptación completa en navegador y PostgreSQL sobre la versión consolidada.

## Experiencia propuesta por rol

| Perfil | Pantalla inicial y navegación |
|---|---|
| Estudiante o docente | **Buscar bienes**, **Mis solicitudes** y **Mis préstamos**. Desde un bien se consulta la regla aplicable y se solicita el intervalo elegido. |
| Encargado con atribución administrativa | **Hoy**, con bloques **Por revisar**, **Por entregar**, **Por recibir** y **Atrasados**. Cada bloque abre un listado filtrado. Desde la fila se llega a la acción con el registro preseleccionado. |
| Administración y gestión | Acceso a **Usuarios**, **Inventario**, **Políticas**, **Vinculación Académica** y **Reportes**, según la atribución vigente. |
| Docente con atribución administrativa | Separar **Mis solicitudes** de **Solicitudes por revisar**. Otra persona autorizada debe confirmar su propia reserva. |

Aplicar en todos los módulos: etiquetas consistentes, acción principal visible, mensajes de error junto al dato que se debe corregir, estados de carga y estados vacíos, navegación por teclado y formularios utilizables en celular. Conservar los datos ingresados si falla una solicitud. Cargar primero la pantalla visible y permitir reintentar la consulta de ese módulo. Mostrar las horas de operación en Lima incluso cuando el navegador use otra zona.

## Cambios por módulo

### 1. Usuarios y acceso

- Añadir búsqueda administrativa por nombre, código o CUI y filtros por rol y estado. Limitar los datos visibles a los necesarios según el permiso.
- Crear una **ficha de usuario** con identidad, rol, permisos, reservas pendientes y próximas, préstamos abiertos o vencidos e historial. Reutilizar las consultas de seguimiento de Reportes.
- Separar **Editar datos**, **Cambiar rol**, **Gestionar atribución administrativa** y **Desactivar cuenta**. Un cambio de rol debe mostrar sus efectos antes de guardar, solicitar un motivo, validar los datos del nuevo perfil, revocar las sesiones y conservar el historial asociado a la persona.
- Proteger al último administrador activo en el backend, incluso ante dos operaciones simultáneas. Definir recuperación de acceso y quién puede conceder o retirar atribuciones.
- Al desactivar una cuenta, resolver sus reservas futuras según la política aprobada. Mantener los préstamos existentes disponibles para devolución administrativa.
- Antes de exponer el sistema, exigir una clave JWT de producción explícita, rechazar el valor predeterminado de desarrollo y verificar un límite de intentos de inicio de sesión.

**Aceptación.** El encargado encuentra a una persona, revisa sus operaciones, cambia un rol con motivo y verifica que los permisos nuevos se aplican sin perder el historial. La aplicación impide desactivar al último administrador.

Referencias actuales: [rutas de usuarios](../../app/api/usuarios.py), [casos de uso](../../app/application/usuarios.py), [autenticación](../../app/core/seguridad.py), [configuración](../../app/core/configuracion.py).

### 2. Catálogo e Inventario

- Separar **Buscar bienes** para solicitantes de **Gestionar inventario** para encargados. Buscar por nombre o código y filtrar por tipo, categoría y estado.
- Reemplazar el alta repartida en cuatro formularios por **Registrar bien**. Elegir tipo y categoría existentes, completar descripción de la ficha y registrar el código, ubicación, condición y accesorios del ejemplar. Dejar los campos opcionales en una sección adicional. Permitir copiar la descripción para registrar otro ejemplar.
- Guardar ficha y unidad como una sola operación. Si falla la unidad por un código duplicado, el sistema debe conservar los datos del formulario y revertir cualquier alta parcial.
- Añadir transiciones de mantenimiento, reincorporación y baja con motivo, responsable y fecha. Mostrar las reservas futuras afectadas antes de cambiar el estado.
- Distinguir **disponible físicamente** de **reservable en el intervalo elegido**. La disponibilidad futura debe considerar el estado, la política, los préstamos abiertos y las reservas confirmadas. El encargado puede ver el detalle técnico del ejemplar. El solicitante necesita lo suficiente para elegirlo.
- Mantener inicialmente un ejemplar por ficha. Si el equipo confirma que registra ejemplares idénticos con frecuencia, diseñar y migrar a una ficha compartida por varias unidades.

**Aceptación.** Registrar dos proyectores similares con códigos distintos sin duplicar una categoría. Buscar uno por código, consultar su historial y devolverlo a inventario después de mantenimiento, con trazabilidad.

Referencias actuales: [casos de uso de catálogo](../../app/application/catalogo.py), [modelos de inventario](../../app/infrastructure/modelos_inventario.py), [formularios](../../frontend/index.html).

### 3. Reservas

- Proponer el recorrido **Elegir intervalo → Ver bienes reservables → Revisar reglas y propósito → Enviar**. Mostrar la política aplicable y el siguiente paso antes de confirmar el envío.
- Ofrecer alternativas cuando una unidad no esté disponible y conservar el propósito ya escrito. La consulta de disponibilidad orienta al usuario y la decisión de confirmación vuelve a validar las condiciones vigentes.
- En **Mis solicitudes**, mostrar bien, horario, estado, motivo de rechazo o cancelación y la acción disponible. En la bandeja administrativa, filtrar por nombre, código, estado e intervalo.
- Diferenciar **pendiente de revisión**, **confirmada por iniciar**, **confirmada en curso**, **terminada sin entrega**, **atendida**, **rechazada** y **cancelada**. Una pendiente deja de ser confirmable al llegar su inicio. Una confirmada se puede entregar desde el inicio hasta antes del fin. Después del fin, mostrar que terminó sin entrega.
- Aplicar primero la clasificación operativa en consultas y Reportes. Persistir una transición automática solo si hace falta notificar, auditar o ejecutar un proceso posterior. Evitar estados visuales distintos para un mismo registro.
- Mantener la prohibición de autoconfirmación, la cancelación del titular antes del inicio y la exigencia de motivo para decisiones administrativas que corresponda. Normalizar motivos en el backend.

**Aceptación.** Dos personas solicitan la misma unidad con horarios cruzados. Una confirmación prevalece y la otra recibe un mensaje comprensible. Una reserva que termina sin entrega se presenta igual en el listado, en la ficha del usuario y en Reportes.

Referencias actuales: [casos de uso de reservas](../../app/application/reservas.py), [disponibilidad, cruce y cupo](../../app/application/politicas.py), [pantalla de reservas](../../frontend/reservas.js).

### 4. Préstamos y devoluciones

- Priorizar **Por entregar**, **Por recibir** y **Atrasados**, con el historial en una vista aparte. Abrir la entrega desde una reserva confirmada con persona y unidad preseleccionadas.
- En la devolución, mostrar la condición y los accesorios de entrega al lado de los recibidos. Registrar destino disponible, mantenimiento o baja según la inspección.
- Alinear la condición de devolución a **100 caracteres** mientras se copie al campo de condición de la unidad, que tiene ese límite en PostgreSQL. Si hacen falta observaciones largas, modelarlas como un campo separado del acta.
- Mantener que el vencimiento deja el préstamo abierto y la unidad prestada. Guardar cambios de estado y auditoría en la misma transacción.
- Usar la hora del servidor para el registro ordinario. Si se autoriza una corrección de hora real, conservar también la hora de digitación y exigir motivo y permiso. Definir qué sucede con una entrega o devolución en el límite de cierre.

**Aceptación.** Entregar desde la reserva seleccionada, ver cómo cambia el inventario, dejar vencer el préstamo y registrar una devolución con accesorio faltante y destino mantenimiento. Comparar la interfaz con el estado persistido.

Referencias actuales: [operaciones de préstamo](../../app/application/prestamos.py), [esquema de devolución](../../app/application/esquemas.py), [modelos de préstamos](../../app/infrastructure/modelos_prestamos.py), [interfaz](../../frontend/prestamos.js).

### 5. Políticas

- Mostrar primero las reglas vigentes y ofrecer filtros por **rol, tipo y fecha de vigencia**. Separar el historial de la edición. Publicar una nueva versión con una comparación de los valores y su fecha de aplicación.
- Añadir **Consultar para un usuario**. El administrador elige persona, tipo y fecha. La aplicación resuelve la política por el rol de la persona y muestra permiso, cupo, duración y vigencia. Mostrar la misma regla en el formulario de reserva.
- Una excepción individual sería una etapa posterior. Antes de incorporarla, acordar precedencia, vigencia, motivo, atribución necesaria y efecto sobre solicitudes pendientes. Evitar duplicar una política por cada persona.
- Definir una fuente de verdad para los valores operativos. Mantener la versión aplicada al confirmar y trasladarla al préstamo. Las publicaciones futuras deben indicar si dejan un intervalo sin política.
- Mantener las reglas acordadas para esta propuesta: hasta **2 bienes simultáneos por persona y tipo**, **3 días corridos para estudiantes** y **7 para docentes**, con posibilidad de configurar límites inferiores por tipo. El calendario de atención es **lunes a viernes de 09:00 a 18:00, hora de Lima**. Registrar por separado las decisiones sobre feriados y cierres excepcionales.

**Aceptación.** Consultar la política de una persona para un tipo y fecha. Publicar un límite menor con vigencia futura y verificar qué aplica antes y después de su inicio y qué versión conserva una reserva ya confirmada.

Fuentes: [reglas actuales](../13-politicas-y-guia-de-uso.md), [publicación y selección](../../app/application/politicas.py), [semillas y versiones](../../app/infrastructure/semillas_politicas.py).

### 6. Vinculación Académica

- Iniciar desde una búsqueda de estudiante. En la ficha mostrar **Periodo**, **Situación** y **Matrícula**. Colocar promedio y créditos en una sección adicional si su uso es esporádico. Gestionar los periodos en una vista administrativa aparte.
- Seleccionar un periodo existente. El resumen actual guarda un nombre con máximo de 30 caracteres, mientras que el catálogo admite nombres de hasta 50. Alinear el contrato y evaluar migrar el resumen a una referencia por ID.
- Mantener separadas matrícula y situación académica. Si se necesita historial por periodo en vez de un resumen actual, definir la identidad y unicidad de cada registro. Acordar escala de promedio y permisos.
- Tratar cualquier requisito académico para reservar como una política nueva que el equipo debe aprobar.

**Aceptación.** Buscar un estudiante, elegir un semestre, registrar una matrícula y consultar sus datos en la misma ficha. Una matrícula duplicada devuelve un mensaje claro y conserva la selección.

Referencias actuales: [operaciones académicas](../../app/application/academico.py), [esquemas académicos](../../app/application/esquemas_academicos.py), [interfaz](../../frontend/academico.js).

### 7. Reportes y seguimiento

- Conservar el resumen administrativo de solo lectura, sus seis tarjetas y la última actualización. Añadir seguimiento **Por usuario** y **Por objeto**, con las mismas consultas que alimentan sus fichas.
- **Por usuario:** historial de reservas y préstamos, con filtros por estado y periodo. **Por objeto:** buscar por código para seguir un ejemplar o agrupar por tipo o ficha para analizar uso.
- Hacer que indicadores como **Por entregar**, **Terminadas sin entrega** y **Préstamos vencidos** abran el listado que justifica el número. Usar la misma definición, filtros y hora de corte en el conteo y en el detalle.
- Etiquetar la fecha filtrada. En préstamos, usar **fecha de entrega** para actividad y **fecha de vencimiento** para atrasos. Paginar el detalle y dejar los totales independientes del tamaño de página.
- Mantener los filtros y el detalle personal bajo permisos administrativos. Considerar exportación del resultado filtrado después de validar privacidad y utilidad. Si se retoma una importación, corresponde a una operación del catálogo.

**Aceptación.** Un administrador busca a una persona y a un ejemplar. El total mostrado coincide con el listado filtrado. Después de registrar una devolución y actualizar, cambian los estados esperados. El solicitante puede consultar su historial propio y recibe una denegación al acceder a Reportes administrativos.

Fuentes: [guía vigente de Reportes](../15-reportes-y-exposicion.md), [ruta](../../app/api/reportes.py), [consultas](../../app/application/reportes.py), [interfaz](../../frontend/reportes.js).

## Política y diseño de datos que requieren acuerdo

| Decisión | Propuesta inicial | Cuándo revisar |
|---|---|---|
| Unidad de reserva | Solicitar un ejemplar identificado por código. | Si el solicitante debe poder pedir cualquier ejemplar compatible, acordar si se asigna al confirmar o al entregar. |
| Atención fuera de horario | Mostrar y validar horas en Lima. Mantener días corridos y validar los extremos del intervalo. | Acordar feriados, cierres y correcciones de hora real. |
| Prioridad de pendientes | Orden visible por cercanía del inicio, con fecha de solicitud como desempate si se adopta ese criterio. | Definir cupo de pendientes si la cola se satura y si existe prioridad institucional. |
| Cuenta desactivada | Resolver sus reservas futuras con una decisión auditada y permitir devolver los préstamos abiertos. | Acordar si la cancelación es automática o requiere revisión del encargado. |
| Política individual | Consultar por persona a través de su rol. | Agregar excepciones solamente con una regla de precedencia aprobada. |
| Historial académico | Mantener el resumen actual y matrícula por periodo. | Decidir si se exige historial por periodo o elegibilidad para solicitar. |
| Múltiples ejemplares por ficha | Alta guiada sobre el esquema actual. | Migrar si se confirma la necesidad frecuente de fichas compartidas. |

## Arquitectura y desarrollo

| Área | Trabajo propuesto |
|---|---|
| Backend | Mantener el monolito modular. Usar rutas para permisos y contrato HTTP, casos de uso para negocio y una sesión para la transacción. Compartir la clasificación de estados y las consultas de disponibilidad, historial y seguimiento. |
| Frontend | Mantener JavaScript nativo y separar la carga por pantalla. Reutilizar componentes simples para filtros, listas, estados, formularios y mensajes de error. |
| PostgreSQL | Inventariar el esquema desplegado antes de cambiarlo. Reconciliar las migraciones históricas, fijar una base reproducible y probar cada migración sobre una copia. Verificar claves, índices y restricciones. |
| Entornos | Separar desarrollo, demo y piloto. La demo debe generar fechas laborales válidas y usar un reloj controlado en las pruebas. Conservar la protección existente frente a bases con datos ajenos. |
| Integración continua | Añadir comprobaciones de Ruff, formato, mypy y pytest en la rama de integración. Complementar SQLite con una suite pequeña de PostgreSQL para longitudes, restricciones, bloqueos, concurrencia y migraciones. |
| Operación | Registrar eventos útiles para diagnosticar una operación sin exponer contraseñas ni motivos privados en registros de acceso. Preparar respaldo y verificar recuperación antes del piloto. |

Referencias actuales: [sesiones y arranque](../../app/infrastructure/base_datos.py), [validación de esquema](../../app/infrastructure/esquema.py), [migraciones históricas](../../migrations/versions), [datos demo](../../app/application/datos_demo.py), [pruebas](../../tests/conftest.py).

## Pruebas de aceptación y prioridades

Usar cuentas y datos de prueba: dos solicitantes, dos administradores, varias unidades de un mismo tipo y al menos una en mantenimiento. Para la prueba manual, entregar la tarea sin explicar qué botón pulsar. Anotar resultado esperado, observado, mensaje, fecha, evidencia y hallazgos. Comprobar teclado, celular y recuperación ante una consulta fallida.

| Orden | Trabajo | Comprobación para cerrar |
|---|---|---|
| **P0 · Estabilizar** | Arreglar demo y reloj de pruebas, alinear condición de devolución, proteger el último administrador y endurecer la configuración de producción. | Demo utilizable fuera de horario para consulta, suite verde y devolución probada en PostgreSQL con los límites de 100 y 101 caracteres. |
| **P1 · Dar seguimiento** | Compartir estados operativos y añadir ficha de usuario, historial por código y filtros en Reportes. | Los conteos coinciden con sus listados y los datos se limitan según el permiso. |
| **P1 · Simplificar tareas** | Alta guiada, disponibilidad por intervalo y bandeja del encargado. | Un solicitante y un encargado completan reserva, confirmación, entrega y devolución sin asistencia, incluido un conflicto esperado. |
| **P1 · Administrar reglas y perfiles** | Editar usuarios y roles, consultar política por persona y publicar una versión con vigencia clara. | Se verifica el efecto sobre autorización, sesiones, historial, cupo y reservas ya confirmadas. |
| **P2 · Simplificar Académico y consolidar datos** | Ficha académica, selección de periodo y migraciones aprobadas para necesidades confirmadas. | Matrícula sin duplicados y migración validada en una copia con datos existentes. |

Añadir escenarios de concurrencia con sesiones PostgreSQL independientes: confirmaciones cruzadas, doble entrega y doble devolución. Probar los bordes 08:59, 09:00, 18:00 y 18:01, fin de semana, navegador en otra zona horaria y entrega fuera del intervalo. En cada caso, verificar tanto la respuesta como las filas finales de reserva, préstamo, unidad y auditoría.

## Criterio para dar por consolidada la primera entrega

- [ ] El equipo aprobó el calendario, las acciones por rol y los criterios de vencimiento.
- [ ] Se corrigieron los bloqueos de demo, acceso y devolución de la tabla P0.
- [ ] Una persona encuentra un bien y sigue su solicitud sin ayuda.
- [ ] El encargado puede registrar entrega y devolución y seguir la operación por persona y ejemplar.
- [ ] La pantalla, la API, PostgreSQL y Reportes coinciden en estados y conteos.
- [ ] Pasan las comprobaciones automáticas y se adjunta evidencia del recorrido real en navegador y PostgreSQL.

Para convertir este documento en tareas, usar una por resultado comprobable. Registrar **responsable**, **dependencias**, **alcance**, **criterio de aceptación** y **evidencia**. Primero resolver las decisiones que afectan a varios módulos y después preparar los cambios por flujo.
