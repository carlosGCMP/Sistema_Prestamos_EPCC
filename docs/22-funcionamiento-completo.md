# Funcionamiento completo del Sistema de Préstamos EPCC

Alcance vigente de los ocho módulos

## 1. Preparar y abrir el sistema

Sigue el [inicio rápido](../README.md#inicio-rápido) para instalar el proyecto e
iniciar FastAPI y PostgreSQL. La [interfaz](http://127.0.0.1:8000/),
[Swagger](http://127.0.0.1:8000/docs) y [estado de la base](http://127.0.0.1:8000/health/ready)
se sirven desde FastAPI. Para ensayar con datos ficticios usa la [demo aislada](datos-demo.md);
el puerto y el padrón citados en la [entrega del examen](20-guia-entrega-examen-final.md)
corresponden a esa instalación de evaluación.

En Swagger, **Authorize** permite obtener un token con una cuenta de la instancia. Las rutas protegidas usan `Authorization: Bearer <token>`. `POST /auth/token` recibe usuario y contraseña como formulario URL-encoded. Las demás altas, ediciones y decisiones suelen recibir JSON. Inicia con `GET /me` para confirmar la identidad y los permisos del token.

## 2. Cómo viaja una operación

```mermaid
sequenceDiagram
    participant U as Usuario
    participant F as HTML y JavaScript
    participant A as FastAPI
    participant N as Caso de uso
    participant P as PostgreSQL
    U->>F: Llena y envía el formulario
    F->>A: Datos HTTP y token
    A->>A: Valida carga, sesión y permisos
    A->>N: Ejecuta con la sesión de la petición
    N->>P: Consulta, bloquea o actualiza filas
    N->>P: Registra auditoría cuando corresponde
    A->>P: Confirma o revierte la transacción
    A-->>F: Resultado o error
    F-->>U: Actualiza la vista o muestra el mensaje
```

| Capa | Qué revisar primero |
| --- | --- |
| Interfaz | [HTML](../frontend/index.html) define formularios y diálogos. [aplicacion.js](../frontend/aplicacion.js) coordina sesión, navegación y llamadas a la API. Cada módulo tiene su archivo JavaScript y comparte controles en [interfaz.js](../frontend/interfaz.js) y [formularios.js](../frontend/formularios.js). |
| API | [main.py](../app/main.py) sirve la interfaz. [rutas.py](../app/api/rutas.py) reúne los ocho enrutadores de `app/api/`, que conectan HTTP con los casos de uso. |
| Validaciones y permisos | [esquemas.py](../app/application/esquemas.py) y [esquemas_academicos.py](../app/application/esquemas_academicos.py) controlan el formato. Los alias mantienen los campos públicos. [seguridad.py](../app/core/seguridad.py) valida el token, la versión de sesión y la atribución administrativa. |
| Negocio | Cada archivo de `app/application/` agrupa las reglas de un módulo. [comun.py](../app/application/comun.py) comparte horario, acceso a filas y auditoría. |
| Persistencia | [base_datos.py](../app/infrastructure/base_datos.py) inicializa la base y maneja las sesiones. [modelos.py](../app/infrastructure/modelos.py) reexporta los modelos ORM por dominio. Los SQL de referencia están en [base de datos](../base%20de%20datos). |

La interfaz ayuda con mensajes y controles. La API vuelve a validar cualquier operación, incluso cuando se ejecuta desde Swagger. Un `401` indica acceso sin sesión válida. Un `403` indica permiso insuficiente o prohibición de una política. Un `409` señala un conflicto con el estado actual. Un `422` indica datos o fechas inválidos.

## 3. Los ocho módulos

### Usuarios y acceso

- **Frontend.** Iniciar sesión y abrir **Usuarios** como administrador. Registrar persona y cuenta, elegir el rol base y completar el perfil correspondiente. Buscar por nombre, CUI o código. Usar **Editar datos**, **Cambiar rol** o **Desactivar** desde la fila.
- **Backend.** `POST /auth/token`, `POST /auth/logout`, `GET /me`, `GET/POST /people`, `PATCH /people/{id}`, `PATCH /people/{id}/role` y `POST /people/{id}/deactivate`. [usuarios.js](../frontend/usuarios.js) reúne los formularios. [usuarios.py](../app/application/usuarios.py) crea persona, cuenta, solicitante y perfil en una sesión. El cambio de rol invalida las sesiones anteriores. La baja protege al último administrador activo.
- **Base.** `persona`, `cuenta`, `solicitante`, perfiles y `administrador`. El rol base indica el perfil. La fila de `administrador` vincula a una cuenta con la atribución administrativa. Las contraseñas se conservan como hash Argon2.

### Catálogo e Inventario

- **Frontend.** En **Inventario**, un administrador vincula el tipo y la categoría. En **Registrar bien**, escribe nombre, código, categoría y ubicación. Buscar por nombre o código. **Cambiar estado** permite indicar mantenimiento, disponibilidad o baja con motivo. **Seguimiento** abre el historial del ejemplar.
- **Backend.** `/inventory/types`, `/inventory/categories`, `/inventory/items`, `/inventory/units`, `POST /inventory/register`, `GET /inventory/availability` y `PATCH /inventory/units/{id}/state`. [catalogo.py](../app/application/catalogo.py) registra ficha y unidad juntas, consulta disponibilidad y protege las unidades con préstamo abierto o reserva confirmada.
- **Base.** `tipo_de_bien` → `categoria_del_bien` → `bien` → `ficha_de_bien` → `unidad_fisica`. La ficha describe el bien. La unidad identifica al ejemplar y conserva el código único y su estado. La ubicación inicial se registra en `ubicacion_del_bien`.

### Reservas

- **Frontend.** Como estudiante o docente, elegir inicio y fin en hora de Lima, buscar disponibilidad, elegir la unidad y escribir el uso previsto. En administración, abrir **Reservas** para confirmar o rechazar. **Vencida sin revisión** permite al titular pedir otro intervalo y al administrador rechazar con motivo.
- **Backend.** `GET/POST /reservations`, `POST /reservations/{id}/decision` y `POST /reservations/{id}/cancel`. [reservas.py](../app/application/reservas.py) crea la solicitud pendiente. Al confirmar bloquea las filas relevantes, vuelve a comprobar horario, vigencia, disponibilidad, cupo y cruces, y registra la aprobación. El plazo de confirmación termina al inicio solicitado. El titular puede cancelar antes de ese inicio. `prioritize=true` ordena la bandeja por pendientes próximas y entregas vigentes antes del historial; `phase=EN_CURSO` filtra las reservas para el formulario de entrega antes de aplicar el límite.
- **Base.** `solicitud_de_reserva` conserva el historial. Al confirmar se crea `registro_de_reserva`; la auditoría conserva la política aprobada. `SIN_REVISION` y `SIN_ENTREGA` son fases calculadas a partir del estado y las fechas.
- **Caso límite.** Dos solicitudes pendientes pueden coincidir. Solo una confirmación obtiene el intervalo. Si una reserva termina a las 11:00, la siguiente puede iniciar a las 11:00.

### Préstamos y devoluciones

- **Frontend.** Como administrador, abrir una reserva confirmada y vigente con **Registrar entrega**. Confirmar la fecha de devolución, modalidad, condición y accesorios. Desde **Préstamos**, elegir **Devolver**, completar condición, accesorios y destino. Indicar la hora efectiva en Lima si el registro se hace después de la recepción.
- **Backend.** `GET/POST /loans`, `GET /loans/overview` y `POST /loans/{id}/return`. [prestamos.js](../frontend/prestamos.js) envía los datos y [prestamos.py](../app/application/prestamos.py) registra la entrega o devolución. La entrega exige una reserva vigente y un vencimiento dentro de lo aprobado. La devolución exige hora hábil, no anterior a la entrega ni posterior al momento de registrar. Un préstamo vencido permanece abierto.
- **Base.** La entrega escribe `prestamo`, `prestamo_aprobado_de_reserva`, `entrega_del_prestamo` y `registro_bienes_fisicos_prestamo`. Actualiza la reserva a atendida y la unidad a prestada. La devolución crea `devolucion_del_prestamo`, cierra el préstamo y actualiza la unidad. El índice de préstamos abiertos impide dos préstamos abiertos para el mismo bien.

### Políticas

- **Frontend.** Elegir tipo de bien y rol, consultar una fecha o publicar nueva versión. Opcionalmente, indicar inicio y fin de vigencia. La búsqueda de Reservas muestra la política aplicable al ejemplar.
- **Backend.** `GET/POST /policies`, `GET /policies/applicable` y `GET /policies/{id}/history`. [politicas.py](../app/application/politicas.py) aplica la versión vigente al inicio de la reserva. Se permiten hasta tres días corridos para estudiantes, siete para docentes y dos bienes simultáneos del mismo tipo. La versión puede reducir esos límites o denegar el acceso. Horario operativo de lunes a viernes, 09:00 a 18:00, hora de Lima.
- **Base.** `politicas_del_prestamo`, `reglas_del_prestamo`, `version_de_la_politica`. Publicar crea una versión y ajusta la vigencia. La entrega conserva la política aprobada en el préstamo.

### Vinculación Académica

- **Frontend.** Como administrador, abrir **Vinculación Académica**, crear un período y seleccionar estudiante y período. Usar **Registrar matrícula** o **Actualizar situación académica**. Revisar el historial de matrículas y la última situación.
- **Backend.** `GET /academic/students`, `GET/POST /academic/terms`, `GET/POST /academic/records` y `GET/POST /academic/enrollments`. [academico.py](../app/application/academico.py) exige estudiante y período válidos e impide repetir una matrícula. La situación se conserva como un resumen por estudiante y mantiene los promedios y créditos si el formulario solo modifica la situación.
- **Base.** `solicitante_estudiante`, `semestre_academico`, `matricula_realizada`, `informacion_estudiante`. El criterio de reserva depende de la política de préstamo.

### Reportes

- **Frontend.** Abrir **Reportes** como administrador para ver totales. En **Seguimiento**, elegir usuario o ejemplar y, si se necesita, un intervalo. El formulario valida objetivos y fechas antes de consultar.
- **Backend.** `GET /reports/summary` y `GET /reports/tracking`. [Frontend de Reportes](../frontend/reportes.js) actualiza la vista. [Consultas](../app/application/reportes.py) agrupa estados, calcula el vencimiento y pagina el seguimiento.
- **Base.** Consulta tablas de personas, inventario, reservas y préstamos. El estado por fecha se calcula durante la consulta. Los filtros de fecha siguen la hora de Lima y la API usa el final exclusivo.

### Sanciones

- **Frontend.** El administrador elige un préstamo e ingresa tipo y motivo. El titular abre **Sanciones** y puede apelar una vez. Administración resuelve con motivo según el estado.
- **Backend.** `GET/POST /sanctions`, `POST /sanctions/{id}/appeal` y `POST /sanctions/{id}/decision`. [Interfaz](../frontend/sanciones.js) y [casos de uso](../app/application/sanciones.py) comprueban titularidad, administración y transición permitida. El bloqueo activo impide solicitudes nuevas. La apelación suspende el bloqueo mientras se resuelve.
- **Base.** `sancion`, sus catálogos, `apelacion_de_sancion` y `cumplimiento_de_sancion`. Los motivos y decisiones también dejan evidencia en auditoría.

## 4. Qué hace PostgreSQL

- **Arranque.** `inicializar_base_datos()` verifica la conectividad y el esquema y crea las tablas faltantes. Registra catálogos y semillas. Para bases existentes, la compatibilidad del esquema se valida antes de operar. El arranque habitual crea tablas faltantes mediante los modelos SQLAlchemy.
- **Sesión.** La dependencia `obtener_sesion()` comparte una sesión dentro de una petición. El commit confirma todos los cambios de la operación. Un error revierte esos cambios. `flush()` sincroniza cambios para poder obtener identificadores durante la transacción.
- **Integridad.** Claves foráneas vinculan cuenta, solicitante, unidad, reserva y préstamo. Las reservas concurrentes se deciden bajo bloqueo y nuevo cálculo de cruces. La trazabilidad se guarda en `registro_auditoria` e `historial_de_cambios`.
- **Tipos.** El esquema contiene 45 tablas. Los identificadores `BIGINT` se devuelven como texto en JSON. Los horarios con zona se almacenan y comparan como instantes, y la interfaz los muestra en hora de Lima.
- **Datos de evaluación.** La [demo aislada](datos-demo.md) explica cómo cargar datos ficticios reproducibles mediante `python -m app.cargar_demo --evaluacion`.

Para observar los conteos con una consulta de lectura en PostgreSQL:

```sql
SELECT rol, count(*) FROM persona GROUP BY rol ORDER BY rol;
SELECT count(*) AS fichas FROM ficha_de_bien;
SELECT estado, count(*) FROM unidad_fisica GROUP BY estado ORDER BY estado;

SELECT count(DISTINCT p.id_unidad_fisica) AS bienes_prestados,
       count(*) FILTER (WHERE p.fecha_vencimiento < CURRENT_TIMESTAMP) AS vencidos
FROM prestamo p
JOIN unidad_fisica u USING (id_unidad_fisica)
WHERE p.estado IN ('ACTIVO', 'VENCIDO') AND u.estado = 'PRESTADA';
```

## 5. Repaso y decisiones pendientes

Haz un recorrido completo con una cuenta ficticia de cada rol. Sigue una acción en la pestaña **Red** del navegador, ubica su ruta en Swagger, abre el caso de uso y comprueba el resultado desde Reportes o una consulta SQL de lectura. Para la entrega y devolución, usa un bien distinto a los cinco que acreditan el requisito de artículos prestados.

Queda por acordar cómo corregir políticas programadas y si la fecha de fin de
vinculación debe limitar el acceso de una cuenta activa. El código aplica el
bloqueo de sanciones a las nuevas solicitudes y a la confirmación de las
pendientes. Al desactivar a un titular se cancelan sus reservas pendientes o
confirmadas cuyo intervalo aún no termina; los préstamos abiertos conservan
su devolución. Los historiales de Reservas y Sanciones se pueden recorrer por páginas.
La bandeja de entregas filtra las reservas vigentes antes de aplicar su límite.
Préstamos y el seguimiento de Reportes también ofrecen paginación. La [revisión funcional](historico/19-revision-funcional-consolidacion.md)
y la [verificación de formularios](historico/21-verificacion-frontend.md) documentan
el comportamiento observado en versiones anteriores.
