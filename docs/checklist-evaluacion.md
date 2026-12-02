# Lista de verificación de la evaluación

La validación se hizo en `epcc_eval_ux_verificacion` con 49 filas ficticias
de prueba en el CSV. La base de evaluación anterior se mantuvo separada.

## Módulos y calidad de interfaz

- [x] **Usuarios.** Acceso administrativo, formulario, consulta y validación en línea.
  [Captura](capturas/people.png) · [Pruebas de API](../tests/test_auth_and_api.py)
- [x] **Catálogo e Inventario.** Listado, búsqueda, orden, paginación, formulario y
  protección ante doble envío. [Captura](capturas/inventory.png) · [Pruebas funcionales](../tests/test_consolidacion.py)
- [x] **Reservas.** Vista por rol y bandeja administrativa. Se verifican concurrencia,
  cruce y validación de turno en PostgreSQL.
  [Captura](capturas/reservations.png) · [Pruebas funcionales](../tests/test_consolidacion.py)
- [x] **Préstamos.** Consulta, entrega y devolución cubiertas por pruebas funcionales.
  [Captura](capturas/loans.png) · [Pruebas de entrega y devolución](../tests/test_lending_workflow.py)
- [x] **Reportes.** Resumen de PostgreSQL y seguimiento. [Captura](capturas/reports.png) · [Pruebas](../tests/test_reportes.py)
- [x] **Sanciones.** Historial por rol. Alta, bloqueo, apelación y resolución cubiertos por
  pruebas funcionales. [Captura](capturas/sanctions.png) · [Pruebas funcionales](../tests/test_consolidacion.py)
- [x] **Navegación.** Las seis pantallas de administración se revisaron a 1440 y 390 px.
  Estudiante, docente y administrativo sin atribución recorrieron sus cuatro vistas.
  Se probaron foco del título y del primer error, salida del 404 y mensajes del 403
  y sesión vencida. [Capturas](capturas/README.md)
- [x] **Verificación técnica.** `npm run lint` y `npm run build` correctos.
  175 pruebas superadas con PostgreSQL, incluidas las dos de concurrencia.

## Datos de prueba

| Requisito | Estado y evidencia |
| --- | --- |
| Alumnos del curso | Pendiente el CSV definitivo. La prueba importó 49 de 49 filas ficticias, verificadas por código universitario. |
| ≥5 docentes y ≥2 administrativos | 5 docentes y 2 administrativos con cuenta activa. Además, hay 51 estudiantes activos, incluidos dos de referencia. |
| ≥20 artículos | 20 unidades físicas en dos categorías. |
| 5 prestados | 5 unidades físicas distintas en estado prestada, cada una con préstamo abierto. |
| Hash de claves | 58 de 58 cuentas con Argon2id. |
| Repetición de carga | El segundo intento con el mismo CSV detectó el padrón y conservó los registros. |

### Consultas de evidencia

```sql
SELECT p.rol, count(*) AS cuentas_activas
FROM persona AS p JOIN cuenta AS c USING (id_persona)
WHERE p.activo AND c.estado = 'activa'
GROUP BY p.rol ORDER BY p.rol;

SELECT count(*) AS unidades, count(DISTINCT b.id_categoria) AS categorias
FROM unidad_fisica AS u
JOIN ficha_de_bien AS f USING (id_ficha)
JOIN bien AS b USING (id_bien);

SELECT count(DISTINCT p.id_unidad_fisica) AS prestadas_con_prestamo_abierto
FROM prestamo AS p JOIN unidad_fisica AS u USING (id_unidad_fisica)
WHERE u.estado = 'PRESTADA' AND p.estado IN ('ACTIVO', 'VENCIDO');

SELECT count(*) FILTER (WHERE contrasena_hash LIKE '$argon2id$%') AS argon2id,
       count(*) AS total
FROM cuenta;
```

Para validar el padrón definitivo, compara cada código del CSV local con
`solicitante_estudiante.codigo_universitario` y comprueba que su persona y su
cuenta figuren activas. El total de estudiantes incluye las dos cuentas de
referencia y solo por sí mismo no acredita coincidencia con el padrón.

## Fuera de alcance o pendiente

- **Políticas y Vinculación Académica** fueron retirados de la interfaz y de la
  API en el commit anterior `0b18909`. No se consideran módulos activos en esta
  entrega. Las reglas de reserva se siguen ejecutando.
- **Padrón real.** Se requiere el CSV del curso para verificar el requisito
  de cobertura sobre la base definitiva.
- **Accesibilidad.** Se hizo revisión dirigida de contraste, foco y teclado.
  Queda pendiente una revisión con lector de pantalla y sobre otros navegadores.
