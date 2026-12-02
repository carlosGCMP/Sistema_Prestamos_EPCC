# Guía de funcionamiento por rol

La aplicación vigente tiene seis módulos. Al ingresar, el servidor comprueba
credenciales y devuelve la sesión. El permiso administrativo pertenece a la
cuenta. La interfaz habilita las acciones según el rol y el servidor verifica
cada operación.

## Estudiante y docente

1. Abre **Inventario**. Busca por nombre o código. Usa **Reservar** en un ejemplar
   para abrir la solicitud. La lista de inventario describe el estado físico.
2. En **Reservas**, selecciona el bien y un turno del mismo día o indica el retiro
   y la devolución en Lima. Lee los límites y escribe el uso previsto. Envía la
   solicitud y verifica que aparezca como **Solicitada**.
3. Revisa **Mis reservas**. Puedes cancelar las tuyas antes del inicio. Si pasó
   la hora sin revisión, puedes presentar una nueva solicitud. Una confirmación
   habilita el retiro durante el horario aprobado.
4. Consulta **Préstamos**. Tras la entrega aparece el ejemplar, el vencimiento y
   el estado. Entrega el bien al responsable para que registre la devolución.
5. Consulta **Sanciones**. Si corresponde, abre una sanción activa propia y
   presenta una apelación con motivo.

## Personal administrativo sin atribución

Entra a Inventario y a sus vistas personales de Reservas, Préstamos y Sanciones.
El rol por sí mismo carece de permiso para solicitar reservas o administrar
otras cuentas. Las vistas pueden quedar vacías si la persona carece de historial.

## Cuenta con atribución administrativa

1. **Usuarios.** Registra una persona con su rol base y perfil. Consulta, edita
   datos o cambia el rol con motivo. Para desactivar, confirma el aviso. La
   operación preserva el historial y protege al último administrador activo.
2. **Inventario.** Crea un tipo y una categoría si no existen. Usa **Registrar
   bien** para guardar ficha y ejemplar juntos. El estado se cambia con motivo.
   La baja pide confirmación. El servidor protege las unidades comprometidas.
3. **Reservas.** Revisa solicitudes pendientes. Confirma el turno o rechaza con
   motivo. **Confirmar para retiro ahora** adelanta el turno cuando todavía se
   puede decidir y se cumplen horario, disponibilidad y reglas. Su duración se
   conserva. Solo el servidor acepta el cambio.
4. **Préstamos.** Selecciona una reserva confirmada vigente y registra entrega
   con condición, accesorios, modalidad y vencimiento. Para devolver, indica
   condición, accesorios y destino de la unidad. Si la devolución se registra
   después, puedes indicar la hora efectiva admitida por la regla.
5. **Reportes.** Consulta estados agregados. Selecciona persona o ejemplar para
   seguir sus reservas y préstamos. Puedes filtrar por fechas y pasar de página.
6. **Sanciones.** Selecciona un préstamo, tipo y motivo. Resuelve una sanción
   según el estado vigente. Las sanciones del propio préstamo requieren otro
   administrador.

## Cómo llega al código

```mermaid
flowchart LR
  F["HTML y eventos del módulo JS"] --> A["solicitarApi en aplicacion.js"]
  A --> H["FastAPI en app/api"]
  H --> R["Casos de uso en app/application"]
  R --> S["Sesión SQLAlchemy y Psycopg"]
  S --> P["PostgreSQL"]
  H --> J["JSON y actualización de la vista"]
```

| Vista | JavaScript | Ruta y caso de uso |
| --- | --- | --- |
| Usuarios | [usuarios.js](../frontend/usuarios.js) | [Rutas](../app/api/usuarios.py) · [Usuarios](../app/application/usuarios.py) |
| Inventario | [inventario.js](../frontend/inventario.js) | [Rutas](../app/api/catalogo.py) · [Catálogo](../app/application/catalogo.py) |
| Reservas | [solicitud-reserva.js](../frontend/solicitud-reserva.js) y [reservas.js](../frontend/reservas.js) | [Rutas](../app/api/reservas.py) · [Reservas](../app/application/reservas.py) |
| Préstamos | [prestamos.js](../frontend/prestamos.js) | [Rutas](../app/api/prestamos.py) · [Préstamos](../app/application/prestamos.py) |
| Reportes | [reportes.js](../frontend/reportes.js) | [Rutas](../app/api/reportes.py) · [Consultas](../app/application/reportes.py) |
| Sanciones | [sanciones.js](../frontend/sanciones.js) | [Rutas](../app/api/sanciones.py) · [Sanciones](../app/application/sanciones.py) |

**Búsqueda y orden.** Usa los filtros propios de cada módulo para consultar el
servidor. Los controles **Buscar en filas cargadas** y **Ordenar por** operan
sobre lo que devolvió la consulta o la página activa. Inventario y Usuarios
también dividen esa lista en páginas locales.
