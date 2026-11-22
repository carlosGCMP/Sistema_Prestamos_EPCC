# Evaluación del Sistema de Préstamos EPCC

**Grupo 04 · Trabajo Interdisciplinar · UNSA**

**Rama de entrega** `feat/consolidacion-sistema` · **Fecha** 21 de noviembre de 2026

## Alcance y cambios de la rama

La consolidación toma como base `feat/union_01` en `de4c820`. Se mantienen Python, FastAPI, SQLAlchemy, PostgreSQL y HTML, CSS y JavaScript nativo. Los cambios funcionales principales están en `e833356` y `7f6d853`. Esta entrega añade la carga opcional para evaluación y una verificación reproducible de los mínimos.

| Módulo | Qué se puede demostrar | Código principal |
| --- | --- | --- |
| Usuarios y acceso | Alta, inicio de sesión, búsqueda, edición, cambio de rol y desactivación. Sesiones revocadas al cambiar el rol y protección del último administrador activo. | [API](../app/api/routes.py) · [Usuarios](../app/application/usuarios.py) |
| Catálogo e inventario | Tipo y categoría. Alta conjunta de ficha y unidad con nombre, código, categoría y ubicación. Búsqueda por nombre o código, disponibilidad y cambios de estado con motivo. | [Catálogo](../app/application/catalogo.py) · [Formulario](../frontend/consolidacion.js) |
| Reservas | Buscar por intervalo, solicitar, confirmar, rechazar y cancelar. Estado operativo y motivo visible. Al elegir el ejemplar se muestra su política aplicable. | [Reservas](../app/application/reservas.py) · [Interfaz](../frontend/app.js) |
| Préstamos | Entrega desde reserva confirmada, consulta, vencimiento, devolución y actualización de la unidad. Historial propio para el solicitante y global para administración. | [Préstamos](../app/application/prestamos.py) · [Rutas](../app/api/modulos.py) |
| Políticas | Versiones por rol y tipo de bien, consulta por persona y fecha, publicación con vigencia opcional y conservación de la versión aprobada. | [Políticas](../app/application/politicas.py) |
| Vinculación académica | Períodos, situación y matrícula. Una sola selección de estudiante y período. Al actualizar la situación se conservan el promedio y los créditos ya registrados. | [Académico](../app/application/academico.py) |
| Reportes | Totales y estados para administración. Seguimiento de reservas y préstamos por persona, unidad y fechas. | [Consultas](../app/application/reportes.py) · [Interfaz](../frontend/reportes.js) |
| Sanciones | Advertencia o bloqueo manual asociado a un préstamo, consulta, apelación y resolución con motivo. | [Rutas](../app/api/sanciones.py) · [Sanciones](../app/application/sanciones.py) |
| Auditoría y base de datos | Registro de decisiones con actor, entidad y motivo según la operación. Inicialización de catálogos, transacciones e integridad referencial. | [Auditoría](../app/application/comun.py) · [Base de datos](../app/infrastructure/database.py) |

El alcance funcional demostrado comprende los módulos de la tabla. El modelo histórico también contempla **garantías e incidencias**, cuyas tablas existen y cuyos recorridos de usuario siguen pendientes. Antes de afirmar «todos los módulos completos», el equipo debe confirmar si la evaluación incluye esos dos contextos y definir su aceptación si corresponde. La evidencia anterior del modelo está en el [diagrama de dominio](diagramas/modelo-de-dominio.png) y la [descripción del esquema](12-esquema-espanol.md).

## Modelo y arquitectura

```mermaid
flowchart LR
    Persona --> Cuenta
    Persona --> Solicitante
    Cuenta -->|atribuye permiso| Administrador
    Tipo --> Categoria --> Ficha --> Unidad
    Solicitante --> Reserva
    Unidad --> Reserva
    Politica -->|versión aprobada| Reserva
    Reserva -->|entrega| Prestamo
    Administrador --> Prestamo
    Prestamo --> Devolucion
    Prestamo --> Sancion --> Apelacion
    Solicitante --> Matricula --> Periodo
```

Una persona tiene una cuenta y puede aparecer como solicitante. El rol base y la atribución administrativa son distintos. La categoría relaciona el tipo de bien con su ficha. La unidad representa el ejemplar identificado por código. La reserva une solicitante, unidad e intervalo. La entrega registra el préstamo y su responsable. La devolución registra la condición final, los accesorios recibidos y el destino de la unidad.

```mermaid
flowchart LR
    A[HTML y JavaScript] -->|HTTP y JSON| B[Rutas FastAPI]
    B -->|permisos y validación de datos| C[Casos de uso]
    C --> D[Sesión SQLAlchemy]
    D -->|Psycopg| E[(PostgreSQL)]
    C -->|misma transacción| F[Auditoría]
    F --> D
```

Docker inicia PostgreSQL. La aplicación lee `DATABASE_URL`, comprueba el esquema y crea las tablas faltantes y catálogos iniciales. FastAPI abre una sesión por operación. SQLAlchemy confirma el conjunto de cambios si termina correctamente y lo revierte ante un error. Los bloqueos coordinan operaciones sobre la misma persona, unidad o préstamo. La interfaz se sirve desde la API y envía formularios por HTTP. Consulta el [flujo de conexión](11-conexion-y-flujo.md).

## Políticas vigentes en la implementación

| Regla | Aplicación |
| --- | --- |
| Solicitante habilitado | Estudiante o docente con persona y cuenta activas. El permiso administrativo se controla según la atribución. |
| Horario | Lunes a viernes, de 09:00 a 18:00, hora de Lima. Se validan inicio y fin, entrega, vencimiento y devolución. Un intervalo puede atravesar un fin de semana si ambos extremos son hábiles y respeta la duración. |
| Disponibilidad | La unidad debe estar disponible y pertenecer a un catálogo habilitado para préstamo. Una unidad prestada permanece ocupada hasta la devolución. |
| Cupo y duración | Hasta dos bienes simultáneos por persona y tipo. Hasta 72 horas corridas para estudiantes y 168 para docentes. Una versión puede reducir esos valores o denegar el permiso. |
| Cruces | Para intervalos que incluyen el inicio y excluyen el fin hay conflicto si `inicio1 < fin2` e `inicio2 < fin1`. Dos solicitudes pueden quedar pendientes. Al confirmar se revalidan cupo y disponibilidad dentro de la transacción. Solo se confirma una si se cruzan. |
| Administración | Confirma o rechaza un administrador. Otra persona autorizada debe decidir una reserva propia. El titular cancela antes del inicio y una cancelación administrativa requiere motivo. |
| Entrega y devolución | La entrega sucede durante el intervalo de la reserva confirmada y su vencimiento queda dentro del límite aprobado. La devolución registra su condición, accesorios y destino. El cierre es único. |
| Vigencia | Se busca la versión vigente al inicio solicitado y se guarda la versión aprobada con la confirmación. La entrega conserva dicha política. |
| Sanción | La advertencia informa. Un bloqueo activo impide nuevas solicitudes. El titular puede apelar una vez y el bloqueo se suspende mientras se revisa. El motivo y la resolución se registran. |
| Académico | Períodos, matrículas y situaciones son datos administrativos. La elegibilidad de una reserva usa las políticas del préstamo. |

Son reglas implementadas para la evaluación. Calendario de feriados, daños, pérdidas y procedimiento de sanciones requieren validación institucional. Amplía el detalle con la [guía de políticas](13-politicas-y-guia-de-uso.md).

## Evidencia y requisitos de entrega

| Requisito | Evidencia o acción necesaria |
| --- | --- |
| Módulos completos | Demostrar los recorridos de los nueve componentes de la tabla. Acordar con el docente si también exige Garantías e Incidencias. |
| Todos los estudiantes de la clase | Contrastar el padrón oficial con cuentas activas de rol Estudiante. La demo tiene dos estudiantes ficticios. El padrón y los datos de cuentas reales quedan en el entorno autorizado. |
| Cinco docentes y dos administrativos | Verificados en PostgreSQL con la carga de evaluación. Uno de los dos administrativos tiene atribución para operar el módulo. |
| Al menos veinte artículos | Verificadas veinte fichas y veinte unidades identificadas por código en la carga, con quince disponibles al momento de la prueba. |
| Cinco artículos prestados | Verificadas cinco unidades distintas en estado Prestada, ligadas a cinco préstamos abiertos. Hay también un préstamo histórico devuelto. |
| Dominio de la aplicación por el grupo | Cada integrante debe ejecutar el recorrido completo y explicar en qué capa se validan los cambios. Registrar fecha y resultado del ensayo. |
| Informe y documento de actividades | El informe técnico explica el modelo y los módulos. El documento de actividades se apoya en commits verificables y requiere validación de tareas fuera de Git. |
| Código comprimido | Empaquetar desde el commit de entrega. Incluir README, pruebas y fuentes. Usar datos ficticios reproducibles para la evaluación. |

### Preparar la base de evaluación

Desde la raíz y con las dependencias de [instalación de la demo](datos-demo.md#primera-ejecución-en-macos-o-linux):

```bash
docker compose -f docker-compose.demo.yml up -d --wait db
docker compose -f docker-compose.demo.yml exec -T db createdb -U epcc_demo epcc_evaluacion
export APP_ENV=development
export DATABASE_URL='postgresql+psycopg://epcc_demo:epcc_demo@127.0.0.1:5434/epcc_evaluacion'
python -m app.cargar_demo --evaluacion
python -m uvicorn app.main:app --port 8002
```

Usa `createdb` en la primera preparación. La carga protege bases con datos previos y la repetición sobre la demo original intacta conserva las filas. La aplicación queda en [localhost, puerto 8002](http://127.0.0.1:8002/). Las cuentas y claves de demostración se explican en la [guía de la demo](datos-demo.md#entrar-a-la-plataforma). Los docentes adicionales tienen usuarios `demo_docente2` a `demo_docente5` y el segundo administrativo usa `demo_administrativo`, con la clave pública de las cuentas demo ordinarias.

La consulta siguiente verifica cantidades directamente en la base:

```sql
SELECT rol, count(*) FROM persona GROUP BY rol ORDER BY rol;
SELECT count(*) AS fichas FROM ficha_de_bien;
SELECT estado, count(*) FROM unidad_fisica GROUP BY estado ORDER BY estado;
SELECT count(DISTINCT p.id_unidad_fisica) AS unidades_prestadas
FROM prestamo p JOIN unidad_fisica u USING (id_unidad_fisica)
WHERE p.estado IN ('ACTIVO', 'VENCIDO') AND u.estado = 'PRESTADA';
```

### Ensayo que debe completar cada integrante

1. Entrar como estudiante. Buscar un bien por código e intervalo, comprobar la política y solicitarlo.
2. Entrar como administrador. Confirmar la solicitud y explicar qué sucede ante un cruce con otra solicitud.
3. Dentro del turno aprobado, registrar entrega y devolución. Mostrar el estado del ejemplar y su historial en Reportes.
4. Consultar el historial del solicitante, publicar una política, registrar matrícula y mostrar una sanción con su apelación.
5. Explicar el circuito formulario, ruta, caso de uso, sesión, tablas y auditoría. Identificar qué controles siguen activos ante un error.

Usar la matriz de [pruebas de consolidación](17-consolidacion-implementada.md). El conjunto automatizado cubre horarios hábiles y fin de semana, cruces, doble entrega, doble devolución y protección de datos de la demo. La prueba presencial del equipo debe incluir el recorrido individual y registrar su resultado.

## Mejoras y documentación pendiente

1. **Acordar la aceptación funcional.** Definir con el docente si Garantías e Incidencias son obligatorias. Si lo son, entregar formularios, permisos, estados, rutas y pruebas de los dos recorridos.
2. **Cargar y conciliar el padrón.** Usar el listado oficial en el entorno autorizado. Verificar duplicados y activación de cuentas con evidencia agregada. Mantener el padrón y las credenciales reales fuera del repositorio y del ZIP.
3. **Mejorar la operación diaria.** Mostrar conflictos y solicitudes vencidas en una bandeja; ofrecer acciones sobre la fila. Permitir editar ubicación, condición y accesorios sin rehacer la ficha.
4. **Completar la documentación de operación.** Registrar el procedimiento para administración de permisos, calendario de cierres, incidentes, respaldos y restauración. Fijar responsable y fecha de revisión.
5. **Cerrar la evidencia de trabajo.** Validar las contribuciones con cada integrante. Añadir diseño, pruebas, coordinación y documentación cuando haya un artefacto o responsable que lo confirme. Conservar una lista de ensayos individuales con fecha y resultado.
