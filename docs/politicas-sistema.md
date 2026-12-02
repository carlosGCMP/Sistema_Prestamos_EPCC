# Políticas y reglas implementadas

| Regla | Aplicación vigente |
| --- | --- |
| Quién solicita | Estudiantes y docentes con persona y cuenta activas, perfil de solicitante y sin bloqueo de reservas activo. |
| Jornada | Lunes a viernes, de 07:00 a 19:00 en Lima (`America/Lima`), incluidos ambos límites. Se validan retiro y devolución. La duración se cuenta en días corridos. |
| Anticipación | 15 minutos de forma predeterminada, configurable con `RESERVATION_LEAD_MINUTES`. El inicio mínimo se redondea hacia el siguiente minuto si hay segundos. La duración mínima es de 15 minutos. |
| Límites | Hasta 3 días para estudiante, 7 para docente y 2 bienes simultáneos por persona y tipo. Una regla vigente puede reducir el cupo o duración, o denegar el tipo. El cupo suma préstamos abiertos y reservas confirmadas superpuestas. |
| Disponibilidad | Tipo habilitado, unidad disponible y sin préstamo abierto ni reserva confirmada cruzada. Dos turnos contiguos son compatibles porque se usa `[inicio, fin)`. |
| Confirmar y rechazar | Solo administración. La confirmación ordinaria se hace antes del inicio y exige nueva validación, con bloqueo transaccional. El administrador no puede confirmar su propia solicitud. El rechazo exige motivo. |
| Adelantar retiro | Solo al confirmar una pendiente antes de su inicio, reemplazando el turno por uno desde el momento actual con igual duración. Se verifica que el nuevo intervalo sea admisible. Una denegación deja el turno original. |
| Cancelar | El titular puede cancelar una pendiente o confirmada antes del inicio. Administración puede cancelarla con motivo. |
| Entregar | Requiere una confirmada dentro del turno. El vencimiento debe ser posterior a la entrega y estar dentro del intervalo aprobado. Se registra el préstamo y la unidad pasa a prestada. |
| Devolver | Requiere un préstamo abierto y fecha válida entre la entrega y el momento de registro, en jornada. Cierra el préstamo y actualiza el estado físico. |
| Vencimiento | Una reserva pendiente que llega al inicio se presenta sin revisión. Una confirmada que terminó sin retiro se presenta sin entrega. Un préstamo vencido permanece abierto y ocupa la unidad. |
| Sanciones | El administrador registra advertencia o bloqueo de reservas con motivo. El titular puede apelar una activa una vez. La apelación suspende el bloqueo. La resolución puede ratificar, anular o marcar cumplida según estado. |
| Permisos de lectura | Los usuarios comunes ven sus propias operaciones. La administración consulta el conjunto y accede a Usuarios y Reportes. |
| No implementadas en la interfaz vigente | Publicación y edición de políticas, gestión de vinculación académica y matrícula. Las tablas de soporte permanecen en el esquema. |
| No implementadas como procesos operativos | Renovaciones, multas, garantías, incidencias, calendario de feriados y cierre automático de préstamos. |

**Persistencia.** Las operaciones de escritura y sus eventos de auditoría
comparten la sesión de la petición. La política aplicada se conserva al aprobar
y puede recuperarse al entregar. Las reglas por defecto se inicializan donde
faltan para el tipo y rol.

Código de referencia. [Límites](../app/core/reglas.py) ·
[Configuración](../app/core/configuracion.py) ·
[Horario y bloqueos](../app/application/comun.py) ·
[Reglas de reserva](../app/application/reglas_reserva.py) ·
[Decisiones](../app/application/reservas.py) ·
[Préstamos](../app/application/prestamos.py) · [Sanciones](../app/application/sanciones.py).
