# Paridad funcional

Comparación con `7d9b1eb`. El rediseño conserva los enrutadores, métodos,
esquemas, campos HTTP y código de negocio. Se comprobó por diferencia de Git
que `app/` y `migrations/` son idénticos. Se compararon 24 formularios y
160 elementos de formulario, incluidos identificadores, nombres, opciones
y atributos de validación.

Cada fase pasó `npm run lint`, `npm run build` y una revisión de acceso
y de las vistas modificadas en Chromium. La suite completa pasó **175 pruebas**
con PostgreSQL, incluidas las pruebas de concurrencia. El único ajuste a la
suite fue permitir el nuevo identificador de caché de la hoja de Reportes.

| Pantalla | Acciones originales conservadas | Evidencia |
| --- | --- | --- |
| Acceso y cuenta | [x] Inicio y cierre de sesión. [x] Restauración y sesión expirada. [x] Menú visible según atribución. | Acceso de cuatro roles. Flujo real con cierre de sesión. Recarga con sesión vigente y prueba aislada de respuesta 401. |
| Inventario | [x] Consultar, buscar, ordenar y paginar. [x] Registrar bien con ficha y unidad. [x] Crear tipo o categoría, completar ficha y repetir bien. [x] Cambiar estado con motivo y confirmar baja. [x] Reservar o abrir seguimiento. | Recorrido por rol. Pruebas de filtros, paginación y alta, y prueba de formulario 422 con foco y doble envío. La reserva se inició desde un ejemplar real. Manejadores y campos conservados. |
| Reservas | [x] Solicitar y elegir ejemplar o turno. [x] Ver historial y paginar. [x] Cancelar, pedir otro horario, confirmar, adelantar retiro o rechazar. [x] Abrir la entrega. | Solicitud y aprobación desde navegador con PostgreSQL. Suite de horario, cruces, rechazo, cancelación, retiro inmediato y concurrencia. |
| Préstamos | [x] Seleccionar reserva, registrar entrega y consultar estados. [x] Filtrar y paginar. [x] Ver detalle, devolver con fecha opcional y abrir Sanciones. | Entrega y devolución reales desde el navegador con reloj controlado en un servidor de prueba. Mismos campos, manejadores y pruebas de API. |
| Usuarios | [x] Consultar, filtrar, ordenar y paginar. [x] Registrar, editar, cambiar rol, desactivar y abrir seguimiento. | Vista administrativa y alcance por rol verificados. Pruebas de API de alta, edición, cambio de rol y baja. Mismos diálogos, campos y llamadas. |
| Reportes | [x] Actualizar métricas. [x] Consultar por persona o ejemplar, filtrar por fechas, limpiar y paginar. | Resumen real y pruebas de seguimiento. Las barras reutilizan los mismos conteos y etiquetas. Sin nuevas llamadas. |
| Sanciones | [x] Registrar advertencia o bloqueo, ver historial y paginar. [x] Apelar y resolver según rol. | Vista de cuatro roles y pruebas funcionales de sanción, bloqueo, apelación y resolución. Formularios y llamadas idénticos. |
| Errores | [x] Volver desde el 404. [x] Cerrar un aviso 403. [x] Volver a ingresar tras expirar. | Página 404 con estado real y pruebas de respuestas 403, 401 y 503. El aviso de mantenimiento reintenta el chequeo existente. |

## Accesibilidad y evidencia visual

- Escritorio, tablet y móvil revisados a 1440, 768 y 390 px. Se verificaron el
  foco de campos, el menú con teclado y Escape, la preferencia de tema y la
  reducción de movimiento. El menú conserva el nombre de cada acción al
  quedar reducido a iconos.
- Se comprobaron pares de contraste de texto, estados, acciones, foco y
  contorno de controles en ambos temas. Una auditoría completa con lector
  de pantalla queda fuera de esta verificación.
- [Capturas antes y después](capturas/rediseno.md). [Inventario de acciones](rediseno-inventario.md).
