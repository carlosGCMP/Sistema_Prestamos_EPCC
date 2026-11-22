# Consolidación funcional del Sistema de Préstamos EPCC

Rama de trabajo `feat/consolidacion-sistema`, basada en `feat/union_01` e incorpora los cambios locales de separación de módulos y horario. Esta implementación sirve para evaluar las mejoras con el equipo. Las reglas de la demo se proponen para el proyecto y requieren validación institucional antes de un piloto.

## Cambios por módulo

| Módulo | Flujo disponible | Referencia de código |
| --- | --- | --- |
| Usuarios | Buscar por nombre, código o CUI, filtrar por rol y estado, editar datos, cambiar rol con motivo y consultar operaciones. Un cambio de rol invalida sesiones. La baja conserva préstamos abiertos, cancela reservas futuras y protege al último administrador. | [Rutas](../app/api/routes.py) · [Usuarios](../app/application/usuarios.py) |
| Catálogo e Inventario | Registrar con nombre, código, categoría y ubicación. La ficha y la unidad se guardan juntas. Los datos técnicos son opcionales. Buscar por nombre o código y abrir el seguimiento por objeto. | [Catálogo](../app/application/catalogo.py) · [Interfaz administrativa](../frontend/consolidacion.js) |
| Reservas | Elegir fechas, buscar unidades reservables, consultar las reglas y enviar la solicitud. La confirmación revalida horario, disponibilidad, cupo y cruces. Una reserva confirmada en curso permite abrir la entrega preseleccionada. | [Reservas](../app/application/reservas.py) · [Disponibilidad y políticas](../app/application/politicas.py) |
| Préstamos | Consultar entregas, préstamos abiertos y atrasados. Registrar una entrega por reserva y una devolución por préstamo. La devolución muestra los datos de entrega y actualiza la unidad según el resultado de la inspección. | [Préstamos](../app/application/prestamos.py) · [Rutas](../app/api/modulos.py) |
| Políticas | Publicar por tipo y rol con cupo, duración y permiso. Se puede personalizar el nombre o programar la vigencia. La consulta por persona usa su rol vigente. Cada confirmación conserva la versión aplicada. | [Políticas](../app/application/politicas.py) · [Interfaz](../frontend/modulos.js) |
| Vinculación académica | Seleccionar estudiante y período para registrar matrícula o actualizar la situación. El historial muestra las matrículas del estudiante. Guardar la situación conserva el promedio y los créditos existentes. | [Académico](../app/application/academico.py) · [Interfaz](../frontend/modulos.js) |
| Reportes | Consultar totales y estados operativos. Inspeccionar reservas y préstamos por persona, por objeto o por ambos, con fechas y paginación. Desde Usuarios e Inventario se abre el seguimiento con el contexto elegido. | [Rutas](../app/api/reportes.py) · [Consultas](../app/application/reportes.py) · [Interfaz](../frontend/reportes.js) |
| Sanciones | Registrar una advertencia o un bloqueo a partir de un préstamo, consultar el historial, apelar y resolver. Cada acción conserva su motivo y responsable. | [Rutas](../app/api/sanciones.py) · [Sanciones](../app/application/sanciones.py) · [Interfaz](../frontend/sanciones.js) |

## Reglas operativas de la rama

- Los extremos de una reserva deben caer de lunes a viernes, de 09:00 a 18:00, hora de Lima. Medir la duración en horas corridas permite que un intervalo abarque un fin de semana entre dos extremos válidos. La entrega debe estar dentro del intervalo aprobado y su vencimiento debe respetar el horario. La devolución registrada también respeta el horario.
- Las políticas iniciales permiten dos reservas confirmadas simultáneas por persona y tipo. Duración máxima inicial de 72 horas para estudiantes y 168 para docentes. Los cambios se publican por versiones. Las cuentas activas y la elegibilidad se comprueban en el servidor.
- Para una confirmación, un intervalo ocupa la unidad desde el inicio inclusive hasta el fin exclusivo. Así, terminar a las 11:00 permite otra reserva que empiece a las 11:00. Un préstamo abierto sigue ocupando la unidad después de su vencimiento.
- Dos personas pueden solicitar la misma unidad mientras ambas solicitudes estén pendientes. La primera confirmación válida compromete el intervalo. Una confirmación que se cruce devuelve un conflicto y conserva su estado pendiente para que administración decida qué hacer.
- La situación académica sirve como referencia administrativa. Las reservas aplican las reglas de cuenta activa, rol, horario, cupo, disponibilidad y sanciones vigentes.
- La expiración se muestra como un estado operativo derivado de la hora de consulta. Una solicitud sin confirmar al inicio queda fuera de plazo. Una confirmada que termina sin entrega se distingue de una atendida. Reportes comparte estos criterios.
- Un bloqueo activo impide nuevas solicitudes. La advertencia conserva evidencia sin bloquear. Solo el titular puede apelar y dispone de una apelación por sanción. Mientras se revisa, el bloqueo se suspende. Un administrador puede ratificarlo, anularlo o registrar su cumplimiento según el estado. Una reserva aprobada y una devolución siguen su flujo mientras el titular tiene un bloqueo. Cada decisión exige un motivo.

## Conexión y consistencia

```mermaid
flowchart LR
    Navegador["HTML y JavaScript"] -->|"HTTP / JSON"| Rutas["FastAPI y permisos"]
    Rutas --> Casos["Casos de uso y validaciones"]
    Casos --> Sesion["Sesión SQLAlchemy"]
    Sesion --> Base["PostgreSQL"]
    Casos --> Auditoria["Auditoría en la misma transacción"]
    Auditoria --> Sesion
```

La API verifica los permisos aunque se invoque fuera de la interfaz. Una sesión confirma conjuntamente los cambios o los revierte ante un error. Los flujos que compiten por la misma persona, unidad o préstamo toman bloqueos en PostgreSQL. La disponibilidad mostrada es una consulta inicial y la confirmación toma la decisión definitiva. Se reutilizan las tablas existentes y la conexión del proyecto. El proceso de arranque carga los tipos y estados de sanción requeridos.

## Validación funcional

| Área | Recorrido en navegador con datos ficticios | Comprobaciones automatizadas |
| --- | --- | --- |
| Usuarios | Buscar, editar y cambiar el rol de una cuenta de prueba. | Revocación de sesión, protección del último administrador y cancelación futura. |
| Inventario | Registrar un proyector con cuatro campos y encontrarlo por código desde Reservas. | Alta indivisible, reapertura de una ficha antigua sin unidad, código duplicado y restricciones por estado. |
| Reservas | Buscar por intervalo, solicitar como estudiante y confirmar como administrador. | Conflictos concurrentes, cruces, cupos, permisos, expiración y bordes del horario. |
| Préstamos | Consultar el historial del estudiante, abrir una devolución y comprobar el mensaje del sábado. | Entrega y devolución exitosas con reloj laboral controlado, límites de condición y rechazo de entregas y devoluciones duplicadas en paralelo. |
| Políticas y Académico | Crear un período, rechazar una matrícula duplicada, registrar una nueva, actualizar la situación y publicar una política sin nombre manual. | Período válido, protección de campos históricos y reglas de reserva independientes de la situación académica. |
| Reportes | Consultar un objeto antes y después de registrar su reserva y comprobar el conteo. | Totales, permisos, estado derivado y seguimiento por persona y unidad. |
| Sanciones | Registrar bloqueo desde un préstamo, apelarlo como titular y anularlo como administrador. | Efectos sobre nuevas reservas, historial propio, duplicados, ratificación y cumplimiento. |

Para repetir el recorrido, sigue la [guía de la demo aislada](datos-demo.md). Si la oficina está cerrada, la reserva de entrega de la demo se programa para el siguiente turno hábil. Las pruebas automáticas fijan el reloj cuando validan operaciones dependientes de la hora.

Resultado del 21 de noviembre de 2026. La ejecución predeterminada pasó 145 pruebas y dejó las dos de concurrencia para PostgreSQL. La suite con PostgreSQL habilitado pasó 147 pruebas. Ruff, el formato y mypy pasaron. Starlette emitió un aviso de deprecación sobre el cliente HTTP de pruebas.

```bash
python -m pip install -e '.[dev]'
ruff check .
ruff format --check .
mypy app
python -m pytest
```

La integración en PostgreSQL requiere una base temporal vacía cuyo nombre empiece con `epcc_test_`. Configura `EPCC_TEST_POSTGRES_URL` para esa base y ejecuta:

```bash
python -m pytest tests/test_consolidacion.py tests/test_horario_laboral.py
```

El flujo de [validación de GitHub](../.github/workflows/validacion.yml) prepara su propia base PostgreSQL.

## Decisiones para el equipo

- Aprobar calendario de feriados, permisos y procedimiento de sanciones. Esta demo limita sanciones a advertencias y bloqueos manuales. Los valores de duración y cupo de la demo representan la configuración inicial.
- El esquema conserva una unidad por ficha y un resumen académico vigente por estudiante. Las fichas compartidas, el historial académico por período y las excepciones individuales de política requieren decisiones de modelo y compatibilidad de datos.
- El rol personal se puede cambiar. La atribución administrativa se asigna al dar de alta y queda vinculada al responsable histórico de los préstamos. Su revocación independiente requiere modelar su vigencia.
- La navegación conserva los módulos y ofrece filtros y accesos directos desde cada registro. La bandeja única del encargado, los avisos, el calendario de feriados y las pruebas con usuarios externos quedan como siguientes entregas. Antes de un piloto faltan límites de intentos de acceso y una prueba de recuperación de respaldos.

Para cerrar el alcance funcional, conviene probar con un encargado qué ocurre cuando dos solicitudes coinciden, una confirmada termina sin entrega o un bien se devuelve dañado. La bandeja debería indicar qué solicitud requiere acción y permitir resolverla desde la fila. En Inventario, conviene poder completar o corregir ubicación, condición y accesorios de una unidad ya registrada. Para dar por terminado el trabajo, el equipo puede acordar esos casos, repetirlos con estudiantes y docentes, y guardar la evidencia junto con una prueba de restauración de la base.
