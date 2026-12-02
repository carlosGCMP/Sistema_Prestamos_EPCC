# Políticas y guía de uso

Este documento explica las reglas que aplica la plataforma. Son las reglas acordadas
para este proyecto; no se presentan como un reglamento oficial de la UNSA.

## Las siete políticas

### 1. Quién puede solicitar

Pueden solicitar reservas los **estudiantes y docentes con persona y cuenta activas**.
El personal administrativo administra el sistema cuando tiene esa atribución, pero
no solicita bienes con ese rol. Ser administrador no reemplaza el rol personal.

### 2. Qué bienes se pueden reservar

La unidad debe estar disponible. Su ficha, categoría y tipo deben estar activos y
el tipo debe permitir préstamos. No se puede entregar una unidad en mantenimiento,
dada de baja o que todavía esté prestada.

### 3. Cuántos bienes puede tener una persona

El límite inicial es **2 bienes simultáneos por persona y por tipo de bien**.
Se suman las reservas confirmadas que coinciden en horario y los préstamos que
todavía no se han devuelto. Una reserva pendiente no ocupa un cupo por sí misma.

Ejemplo: si ya tienes dos laptops comprometidas para el mismo horario, no puedes
confirmar una tercera. Una reserva que termina a las 10:00 no se cruza con otra
que empieza a las 10:00. Un préstamo vencido sigue ocupando cupo hasta la devolución.

### 4. Cuánto tiempo dura

| Solicitante | Máximo inicial |
| --- | --- |
| Estudiante | **3 días corridos: 72 horas** |
| Docente o profesor | **7 días corridos: 168 horas** |

El inicio y el fin deben caer de lunes a viernes, entre las 09:00 y las 18:00
(hora de Lima, ambos límites incluidos). El plazo sigue contando días corridos:
por ejemplo, de viernes a las 16:00 a lunes a las 16:00 transcurren 72 horas.
La entrega, el vencimiento indicado al entregar y la devolución se validan
con el mismo horario. La consulta, solicitud anticipada y cancelación por web
están disponibles fuera del horario. El sistema no tiene un calendario de feriados.

El administrador puede publicar un límite menor para un tipo de bien, pero no
puede superar los topes de 3 y 7 días ni el máximo de 2 bienes. La reserva debe
empezar en el futuro y su final debe ser posterior al inicio.

Entregar el bien más tarde **no reinicia el plazo**: el préstamo debe terminar como
máximo al finalizar la reserva confirmada. No se admiten entregas antes de su inicio.

### 5. No puede haber dos reservas para la misma unidad y horario

Antes de confirmar se vuelve a comprobar el horario y el estado de la unidad.
Las solicitudes pendientes no bloquean el inventario; una vez confirmada una,
otra que se cruce no puede confirmarse. La comprobación y el cambio se guardan juntos.

### 6. Quién aprueba

Solo un administrador puede confirmar o rechazar. **No puede confirmar una reserva
propia**, aunque su rol personal sea docente. El rechazo requiere un motivo.
La confirmación debe hacerse antes de que empiece la reserva.

Con el solicitante listo para recoger el bien, el administrador puede elegir
**Confirmar para retiro ahora**. El sistema adelanta el intervalo a la hora
actual, conserva la duración y valida si el nuevo horario está permitido y
disponible. Después aparece **Registrar entrega**. **Confirmar** conserva el
horario solicitado.

Si la hora llega sin confirmación, Reservas y Reportes muestran **Vencida sin
revisión**. La solicitud conserva su estado pendiente en el historial. El titular
puede iniciar una nueva solicitud para el mismo bien y el administrador puede
rechazar la anterior con motivo.

### 7. Quién cancela

El solicitante cancela sus reservas pendientes o confirmadas **antes del inicio**.
Un administrador puede cancelarlas indicando siempre un motivo, incluso si el
horario ya comenzó. Una reserva atendida no se cancela: el bien se devuelve desde
el módulo de préstamos.

## Cómo se configuran y conservan las políticas

- Al crear un tipo de bien se preparan políticas iniciales para estudiante y docente.
- Al iniciar una instalación existente se añaden solo las que nunca se publicaron.
  No se reemplazan las decisiones del administrador ni se reactivan políticas vencidas.
- En **Políticas** se eligen tipo de bien, rol, permiso, cantidad y días. El nombre se
  genera a partir del tipo y el rol. Se puede personalizar o programar la vigencia.
- Cada cambio se publica como **una versión nueva**, conservando el historial.
- Si una política antigua aún toma su permiso de la regla compartida, al publicar
  se registra primero ese permiso en su historial. Así la versión anterior conserva
  el permiso que tenía hasta el fin de su vigencia.
- Se utiliza la versión vigente para la fecha de inicio solicitada. Programar una
  versión futura no desactiva la anterior antes de tiempo.
- Las reservas se validan al solicitar y otra vez al confirmar. Si una solicitud
  pendiente deja de cumplir las reglas, el administrador recibe una explicación.
- Una reserva ya confirmada conserva en su auditoría la versión aprobada. El préstamo
  conserva esa misma información; un cambio posterior no modifica sus condiciones.
- Las reservas antiguas sin versión registrada se validan al entregar el bien.

No se borra el historial. Si no hay una política vigente, se muestra un mensaje
para que el administrador publique una; no se inventa una regla en silencio.

## Uso de cada módulo

### Usuarios e inventario

Un administrador registra personas y cuentas. Nombres, apellidos, documento y correo
son obligatorios. La fecha de fin de una persona es opcional y debe ser posterior
a la fecha de inicio.

Para registrar un bien se eligen su categoría y ubicación y se escriben su nombre y
su código de inventario. La ficha y la unidad se guardan juntas. Los tipos y las
categorías se crean desde la sección de clasificación del inventario.
Cada ejemplar tiene una serie interna única. Si se deja el campo vacío, el
sistema genera una de 16 dígitos. Si se escribe una serie, se rechaza cuando ya
existe, aunque cambien las mayúsculas o los espacios al principio o al final.

### Reservas

1. El solicitante elige un intervalo y busca unidades disponibles por nombre o código.
2. Selecciona una unidad, revisa la regla aplicable y escribe el uso previsto. El sistema
   valida el intervalo y crea una solicitud pendiente.
3. Un administrador confirma o rechaza.
4. Al confirmar se crea también el registro de reserva y se guarda la política usada.

En la tabla administrativa, **Quién solicita** muestra los nombres y apellidos
de la persona, no su número interno. El identificador sigue usándose en la API
para relacionar los registros, sin añadir columnas a la base.

### Préstamos

1. Un administrador elige una reserva confirmada cuyo horario esté vigente.
2. Registra vencimiento, modalidad, condición y accesorios entregados.
3. El sistema registra la hora real de entrega, marca la unidad como prestada y
   la reserva como atendida. También guarda la aprobación y el acta de entrega.
4. Al devolver, el administrador registra condición, accesorios recibidos y destino:
   disponible, mantenimiento o baja.
5. El sistema cierra el préstamo, registra la devolución y actualiza la unidad.

Cada solicitante ve solamente sus préstamos; el administrador ve todos. Un préstamo
fuera de plazo aparece como **vencido**, pero no genera multas automáticas. La hora
de devolución no puede ser futura ni anterior a la entrega. No se permite devolver dos veces.

### Vinculación académica

El administrador selecciona estudiante y período, y registra la matrícula o actualiza
la situación académica. El mismo estudiante y período admiten una sola matrícula.
El historial muestra las matrículas y la última situación registrada. Promedio y
créditos permanecen en los registros existentes cuando se actualiza la situación.
La matrícula y la situación son datos administrativos. La elegibilidad de las
reservas sigue dependiendo de las políticas del sistema.

### Sanciones

Un administrador puede registrar una advertencia o un bloqueo de reservas desde un
préstamo. El código vigente comprueba el bloqueo al solicitar y al confirmar una
pendiente. Una reserva ya confirmada y la devolución pueden continuar. El titular
puede consultar y apelar la decisión. La apelación
suspende el bloqueo hasta que se resuelva. Registrar una sanción exige motivo
y conserva el historial. El alcance de esta versión cubre sanciones manuales y
los recorridos descritos en la [guía de consolidación](17-consolidacion-implementada.md).

## Si algo falla

- **Datos inválidos:** se señala el campo o la regla que debe corregirse.
- **Sin conexión:** comprobar que Uvicorn esté funcionando y abrir la interfaz desde
  `http://127.0.0.1:8000/`, no desde un archivo o servidor de frontend independiente.
- El indicador de conexión consulta el estado real de la API.
- Un error no autoriza a recrear la base. No es necesario borrar tablas para usar estos módulos.

## Para quien mantiene el código

Los casos de uso están separados por módulo en `app/application/`. Comparten
errores, fechas UTC y auditoría en `comun.py`. Las rutas se reúnen en
`app/api/rutas.py`, y `frontend/aplicacion.js` coordina las pantallas.

Se reutilizan las 45 tablas existentes, sin migraciones ni cambios en los SQL originales
o en `app/conexion_python_base_datos.py`. Las políticas y reglas se escriben juntas;
la versión aplicada queda registrada en la auditoría y en el préstamo.

La tabla de aprobación resume fechas por días con final exclusivo para cumplir su
restricción de fechas. Las horas exactas y los límites efectivos siempre se guardan
y comprueban en la reserva y en el préstamo, sin ampliar el plazo concedido.
