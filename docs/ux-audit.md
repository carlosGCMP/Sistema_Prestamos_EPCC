# Auditoría de interfaz

Base revisada: `97532d4`. Se arrancó FastAPI con PostgreSQL y se recorrieron las seis vistas autorizadas como administrador en Chromium a 1440 y 390 px. También se recorrieron las cuatro vistas habilitadas para estudiante, docente y personal administrativo sin atribución. Se revisaron los estilos compartidos y los manejadores de formularios y estados.

| Impacto | Hallazgo inicial | Mejora prevista |
| --- | --- | --- |
| Alto | Al cambiar de vista el foco queda en el menú. La selección se comunica por estilo visual. | Enlace para saltar al contenido, indicador accesible y foco en el título al navegar con el menú. |
| Alto | En móvil, el menú requiere desplazamiento lateral y todas las tablas principales desbordan su contenedor. Los contenedores carecen de indicación y foco propio. | Menú visible en filas. Regiones de tablas desplazables, identificadas y navegables con teclado. |
| Alto | El acceso vencido puede volver al formulario sin explicar el motivo. Los errores de API se muestran de forma distinta según el flujo. | Mensaje de sesión y salidas claras para acceso denegado y recurso ausente. Mantener el detalle del servidor. |
| Alto | La validación de altas enfoca un mensaje genérico. Algunos diálogos y botones de filas admiten doble clic. | Enlazar errores de campos y enfocar el primero. Deshabilitar confirmaciones y envíos durante la operación. |
| Medio | Paletas y bordes se repiten en tres hojas. Los estados préstamo activo, pendiente y vencido tienen jerarquía desigual. | Tokens comunes, foco consistente y etiquetas con texto y colores semánticos. |
| Medio | Vistas y tablas muestran estados vacíos genéricos. Se pierde contexto al cambiar de módulo y al recargar. | Ruta de navegación, carga anunciada, mensajes accionables y búsqueda u ordenación sobre las filas visibles. |
| Bajo | Algunas fechas muestran el mes abreviado. Las etiquetas de seguimiento repiten texto. | Fechas numéricas en Lima y textos breves en español. |

## Decisiones de alcance

La rama actual expone seis módulos. Las pantallas de Políticas y Vinculación Académica fueron retiradas previamente. La auditoría se aplica al alcance de esta rama. Se mantienen los filtros y límites del servidor. Las herramientas nuevas actúan sobre las filas cargadas, con alcance visible al usuario. El modo oscuro se deja fuera de este incremento.

## Mejoras aplicadas

- **Navegación.** Ruta de navegación, foco al cambiar de vista, salto al contenido
  y acciones principales por rol. La cabecera móvil separa la identidad del
  usuario y el botón de salida, y el menú ocupa varias filas.
- **Tablas.** Búsqueda acotada a los resultados cargados, orden y paginación local
  para Usuarios e Inventario. Las demás bandejas mantienen su paginación
  del servidor. Las regiones desplazables tienen nombre, foco y aviso visual.
- **Formularios.** Mensajes junto al campo en español, foco en el primer error,
  estados de procesamiento y confirmación de baja. Se conservan los diálogos de
  rechazo y desactivación. Los controles se bloquean mientras esperan respuesta.
- **Estados y estilo.** Tokens compartidos, etiquetas con texto y color y fechas
  numéricas en Lima. Las combinaciones revisadas de texto, fondo y etiquetas
  tuvieron contrastes entre 4.99:1 y 17.03:1.
- **Errores.** Página 404 y avisos accesibles para recursos ausentes, acceso
  denegado y sesión expirada. El servidor conserva su respuesta original.

Los filtros, el orden y la paginación locales se limitan a las filas que
regresan del servidor. Ese alcance se indica en la interfaz. Las tablas anchas
pueden desplazarse dentro de su región en pantallas pequeñas. Queda pendiente
una auditoría con lector de pantalla y pruebas visuales en otros navegadores.
La revisión de estos puntos está en la
[lista de evaluación](checklist-evaluacion.md).
