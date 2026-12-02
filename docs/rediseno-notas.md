# Dirección del rediseño

Se eligió **Pizarra y cobre**, una propuesta visual para EPCC. Usa tinta azul
oscura, superficies papel, azul de acción y cobre para destacar elementos
institucionales. Se evaluó **Bosque y piedra**, con verde profundo, marfil y
oliva. La primera propuesta distingue mejor esta versión de la anterior y
permite reservar verde para estados favorables. Son propuestas del proyecto.

| Token | Claro | Oscuro |
| --- | --- | --- |
| Fondo de trabajo | `#f1f2f5` | `#101621` |
| Superficie | `#ffffff` | `#192333` |
| Texto principal | `#17263b` | `#f1f5fc` |
| Acción primaria | `#264c88` | `#a8c3ff` |
| Identidad | Azul pizarra y cobre | Azul pizarra y cobre claro |

Tipografía del sistema para una carga local reproducible. La escala de
espaciado parte de 4 px, con radios, niveles de elevación, duración y z-index
centralizados. El logotipo es tipográfico. La iconografía usa un subconjunto
local de Lucide, con el aviso original de licencia y sin dependencias de
ejecución.

## Layout

La navegación vive en un riel lateral en escritorio. Puede reducirse a iconos
y funciona como panel desplegable en tablet y móvil. La barra superior presenta
la ruta activa y un menú con identidad, rol, tema y la acción de cerrar sesión
existente. El área de trabajo tiene ancho máximo, una acción primaria por vista
y tablas desplazables dentro de su propio contenedor. El login usa dos zonas,
con identidad institucional y formulario. Reportes mantiene la ruta del
dashboard y representa con barras los conteos que ya entrega su API.

Las preferencias de tema y panel solo afectan presentación. Los tabs del menú
reutilizan los botones existentes. El lector de pantalla conserva nombres y
estado de navegación. Las animaciones duran 170 ms y se reducen según
preferencias del sistema.

## Propuestas que implicarían cambios funcionales

- Una página HTTP 503 para el documento original cuando FastAPI o un proxy
  esté detenido requeriría configuración del servidor. El rediseño muestra
  mantenimiento dentro de la interfaz si la comprobación existente devuelve
  503. El usuario conserva los controles de reintento.
- Un dashboard independiente, un editor de perfil adicional, búsqueda global
  o nuevos indicadores requerirían definir rutas o datos. El rediseño usa los
  accesos y datos vigentes.
