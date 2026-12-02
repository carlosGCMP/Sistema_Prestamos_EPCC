# Inventario de pantallas y flujos

Base: `7d9b1eb`. Se recorrió la aplicación en Chromium con el PostgreSQL de
demostración. El administrador abrió las seis vistas a 1440 y 390 px. Estudiante,
docente y personal administrativo sin atribución recorrieron sus vistas
permitidas a 1440 px. Las capturas de esta versión están en [Antes](capturas/antes).

| Pantalla | Datos visibles | Acciones vigentes que se deben conservar |
| --- | --- | --- |
| Acceso | Usuario, contraseña y error de ingreso. | Iniciar sesión, restaurar sesión vigente y volver al acceso al cerrar o expirar. |
| Navegación | Identidad, rol, estado de conexión y módulo activo. | Cambiar de módulo mediante el menú, regresar a Inventario y abrir los formularios desde sus accesos directos. Conservar rol y permisos. |
| Catálogo e Inventario | Código, bien, ubicación, condición, estado y, para administración, serie y adquisición. | Buscar, ordenar, paginar, crear tipo y categoría, alta conjunta de ficha y unidad, completar una ficha, repetir un bien, cambiar estado con motivo, iniciar una reserva y abrir seguimiento según rol. |
| Reservas | Bien, solicitante en administración, intervalo, uso, fase y motivo. | Solicitar por turno o por fechas exactas, consultar límites, elegir ejemplar, cancelar, solicitar otro horario, confirmar, confirmar para retiro inmediato, rechazar con motivo y abrir la entrega. |
| Préstamos | Reserva vigente, entrega, vencimiento, estado, atraso e historial. | Registrar entrega, filtrar y paginar, ver detalle, registrar devolución con fecha efectiva opcional y derivar a Sanciones. |
| Usuarios | Datos de perfil, rol y estado. | Buscar, filtrar, registrar, editar, cambiar rol, desactivar con confirmación y abrir seguimiento por persona. |
| Reportes | Totales y distribución por estado de inventario, reservas y préstamos, e historial por persona o ejemplar. | Actualizar, filtrar por objetivo y fechas, paginar y limpiar el seguimiento. Esta vista cumple la función de dashboard. |
| Sanciones | Préstamo, titular, tipo, estado, motivo y decisiones. | Registrar advertencia o bloqueo, consultar historial, apelar y resolver según atribución y estado. |
| Errores | Página 404, aviso 403, sesión expirada y disponibilidad del servidor. | Volver al sistema desde el 404, cerrar el aviso y volver a la misma vista desde el 403, e iniciar sesión otra vez. |

## Componentes y límites de la versión

- Componentes actuales: encabezado, menú, ruta de navegación, enlaces a
  formularios, paneles, formularios, filtros, tablas, paginación, badges,
  diálogos de motivo, confirmación, detalle, devolución, perfil, inventario,
  sanción y error. También hay avisos temporales y estados de carga y sin datos.
- Las rutas HTTP y la lógica viven en FastAPI. Las vistas comparten una página
  HTML y se activan con los mismos manejadores de JavaScript. No se añadió
  ninguna pantalla de negocio ni se recuperaron las vistas retiradas de
  Políticas o Vinculación Académica.
