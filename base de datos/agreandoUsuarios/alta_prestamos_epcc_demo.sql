-- Carga atómica de siete préstamos ficticios para la entrega universitaria.
-- Requiere el padrón, un administrador activo y las unidades del inventario EPCC.
-- Ejecutar con psql -X -v ON_ERROR_STOP=1 sobre epcc_prestamos_demo.
-- Las entregas se simulan en horario de Lima anterior a la ejecución.
-- Una segunda ejecución conserva el historial y no vuelve a prestar las unidades.

DO $alta_prestamos$
DECLARE
    marca CONSTANT text := 'prestamos_epcc_demo_7';
    ahora_lima timestamp := CURRENT_TIMESTAMP AT TIME ZONE 'America/Lima';
    inicio_local timestamp;
    fin_local timestamp;
    inicio timestamptz;
    vencimiento timestamptz;
    solicitud_fecha timestamptz;
    confirmacion_fecha timestamptz;
    tipo_evento_id bigint;
    administrador_id bigint;
    cuenta_admin_id bigint;
    unidad record;
    titular record;
    politica record;
    politica_aplicada json;
    dias_preferidos integer;
    solicitud_id bigint;
    reserva_id bigint;
    aprobacion_id bigint;
    prestamo_id bigint;
    anteriores integer;
    creados integer := 0;
BEGIN
    IF current_database() <> 'epcc_prestamos_demo' THEN
        RAISE EXCEPTION 'Esta carga solo se permite en epcc_prestamos_demo';
    END IF;

    PERFORM set_config('lock_timeout', '5s', true);
    -- Coordina las escrituras de la demo mientras se comprueba la disponibilidad.
    LOCK TABLE public.persona, public.cuenta, public.administrador, public.solicitante,
        public.tipo_de_bien, public.categoria_del_bien, public.bien, public.ficha_de_bien,
        public.unidad_fisica, public.solicitud_de_reserva, public.registro_de_reserva,
        public.prestamo, public.sancion, public.politicas_del_prestamo,
        public.reglas_del_prestamo, public.version_de_la_politica
    IN SHARE ROW EXCLUSIVE MODE;

    -- La marca se guarda en la entrega y sigue allí después de una devolución normal.
    SELECT count(*) INTO anteriores FROM public.entrega_del_prestamo
    WHERE observaciones = marca;
    IF anteriores = 7 THEN
        RAISE NOTICE 'Ya se registraron los siete préstamos; se conserva su estado actual.';
        RETURN;
    ELSIF anteriores <> 0 THEN
        RAISE EXCEPTION 'La carga anterior está incompleta; revisa sus entregas antes de repetirla';
    END IF;

    SELECT a.id_administrador, c.id_cuenta INTO administrador_id, cuenta_admin_id
    FROM public.administrador a
    JOIN public.cuenta c USING (id_cuenta)
    JOIN public.persona p USING (id_persona)
    WHERE p.activo AND c.estado = 'activa'
    ORDER BY a.id_administrador LIMIT 1;
    IF administrador_id IS NULL THEN
        RAISE EXCEPTION 'La demo debe tener una cuenta con atribución administrativa activa';
    END IF;

    SELECT id_tipo_evento INTO STRICT tipo_evento_id
    FROM public.tipo_de_evento WHERE nombre_tipo_evento = 'OPERACION';

    -- Si la oficina no ha abierto, usar el último día hábil. El tope de las 17:00
    -- deja margen antes del cierre de las 18:00, incluso al ejecutar en la noche.
    inicio_local := LEAST(date_trunc('minute', ahora_lima), ahora_lima::date + time '17:00');
    WHILE extract(isodow FROM inicio_local) > 5 OR inicio_local::time < time '09:00' LOOP
        inicio_local := (inicio_local::date - 1) + time '17:00';
    END LOOP;
    inicio := inicio_local AT TIME ZONE 'America/Lima';
    solicitud_fecha := inicio - interval '1 day';
    confirmacion_fecha := inicio - interval '30 minutes';

    FOR unidad IN
        SELECT u.id_unidad_fisica, u.codigo_inventario, u.condicion, u.accesorios,
            t.id_tipo_bien, seleccion.rol, seleccion.orden, seleccion.uso
        FROM (VALUES
            ('EPCC-AULA-001', 'ESTUDIANTE', 1, 'Práctica de programación en laboratorio'),
            ('EPCC-AULA-007', 'ESTUDIANTE', 2, 'Práctica introductoria de visión por computador'),
            ('EPCC-AULA-009', 'ESTUDIANTE', 3, 'Práctica de configuración de red local'),
            ('EPCC-AULA-017', 'ESTUDIANTE', 4, 'Práctica de programación de microcontroladores'),
            ('EPCC-AULA-027', 'ESTUDIANTE', 5, 'Consulta de algoritmos y estructuras de datos'),
            ('EPCC-AULA-014', 'DOCENTE', 1, 'Preparación de una práctica de redes'),
            ('EPCC-AULA-022', 'DOCENTE', 2, 'Preparación de un taller de electrónica didáctica')
        ) AS seleccion(codigo, rol, orden, uso)
        JOIN public.unidad_fisica u ON u.codigo_inventario = seleccion.codigo
        JOIN public.ficha_de_bien f USING (id_ficha)
        JOIN public.bien b USING (id_bien)
        JOIN public.categoria_del_bien c USING (id_categoria)
        JOIN public.tipo_de_bien t USING (id_tipo_bien)
        WHERE u.estado = 'DISPONIBLE' AND f.activo AND c.activo AND t.activo AND t.prestable
        ORDER BY seleccion.rol, seleccion.orden
    LOOP
        SELECT s.id_solicitante, c.id_cuenta INTO titular
        FROM public.solicitante s
        JOIN public.persona p USING (id_persona)
        JOIN public.cuenta c ON c.id_cuenta = s.id_cuenta AND c.id_persona = s.id_persona
        WHERE p.rol = unidad.rol AND p.activo AND c.estado = 'activa'
          AND c.id_cuenta <> cuenta_admin_id
          AND NOT EXISTS (
              SELECT 1 FROM public.prestamo pr
              WHERE pr.id_solicitante = s.id_solicitante AND pr.estado IN ('ACTIVO', 'VENCIDO')
          )
          AND NOT EXISTS (
              SELECT 1 FROM public.solicitud_de_reserva r
              WHERE r.id_solicitante = s.id_solicitante AND r.estado = 'CONFIRMADA'
                AND r.fecha_expiracion > inicio
          )
          AND NOT EXISTS (
              SELECT 1 FROM public.prestamo pr
              JOIN public.sancion sancion USING (id_prestamo)
              JOIN public.tipo_de_sancion ts USING (id_tipo_sancion)
              JOIN public.estado_de_la_sancion es USING (id_estado)
              WHERE pr.id_solicitante = s.id_solicitante
                AND ts.nombre_tipo_sancion = 'BLOQUEO_RESERVAS' AND es.nombre_estado = 'ACTIVA'
          )
        ORDER BY s.id_solicitante
        LIMIT 1;
        IF titular.id_solicitante IS NULL THEN
            RAISE EXCEPTION 'No hay suficientes titulares elegibles del rol %', unidad.rol;
        END IF;

        -- Resolver la política aplicable igual que la API: rol, tipo e inicio de uso.
        SELECT p.*,
            CASE WHEN version.contenido IS NOT NULL THEN
                (version.contenido::jsonb->'permitted') = 'true'::jsonb
            ELSE regla.permitido END AS permitido
        INTO politica
        FROM public.politicas_del_prestamo p
        LEFT JOIN LATERAL (
            SELECT v.contenido FROM public.version_de_la_politica v
            WHERE v.id_politica = p.id_politica ORDER BY v.id_version DESC LIMIT 1
        ) version ON true
        LEFT JOIN public.reglas_del_prestamo regla USING (id_tipo_bien, tipo_solicitante)
        WHERE p.id_tipo_bien = unidad.id_tipo_bien AND p.tipo_solicitante = unidad.rol
          AND p.activo AND p.vigencia_inicio <= inicio
          AND (p.vigencia_fin IS NULL OR p.vigencia_fin > inicio)
        ORDER BY p.numero_version DESC LIMIT 1;
        IF politica.id_politica IS NULL OR politica.permitido IS DISTINCT FROM true
           OR politica.unidad_tiempo <> 'DIAS'
           OR politica.cantidad_maxima_bienes NOT BETWEEN 1 AND 2
           OR politica.tiempo_maximo_prestamo NOT BETWEEN 1 AND
                (CASE WHEN unidad.rol = 'ESTUDIANTE' THEN 3 ELSE 7 END) THEN
            RAISE EXCEPTION 'No hay política válida para % y %', unidad.rol, unidad.codigo_inventario;
        END IF;

        dias_preferidos := CASE WHEN unidad.rol = 'ESTUDIANTE' THEN 3 ELSE 6 END;
        fin_local := LEAST(
            (ahora_lima::date + dias_preferidos) + time '17:00',
            inicio_local + make_interval(days => politica.tiempo_maximo_prestamo)
        );
        WHILE extract(isodow FROM fin_local) > 5 LOOP
            fin_local := (fin_local::date - 1) + time '17:00';
        END LOOP;
        IF fin_local <= ahora_lima OR fin_local < inicio_local + interval '15 minutes' THEN
            RAISE EXCEPTION 'No hay un vencimiento hábil y futuro para %', unidad.codigo_inventario;
        END IF;
        vencimiento := fin_local AT TIME ZONE 'America/Lima';

        IF EXISTS (
            SELECT 1 FROM public.prestamo pr
            WHERE pr.id_unidad_fisica = unidad.id_unidad_fisica AND pr.estado IN ('ACTIVO', 'VENCIDO')
        ) OR EXISTS (
            SELECT 1 FROM public.solicitud_de_reserva r
            WHERE r.id_unidad_fisica = unidad.id_unidad_fisica AND r.estado = 'CONFIRMADA'
              AND r.fecha_reserva < vencimiento AND r.fecha_expiracion > inicio
        ) THEN
            RAISE EXCEPTION 'La unidad % tiene un préstamo o una reserva cruzada', unidad.codigo_inventario;
        END IF;

        politica_aplicada := json_build_object(
            'policy_id', politica.id_politica::text, 'version', politica.numero_version,
            'role', politica.tipo_solicitante, 'item_type_id', unidad.id_tipo_bien::text,
            'name', politica.nombre_politica, 'max_units', politica.cantidad_maxima_bienes,
            'max_duration', politica.tiempo_maximo_prestamo, 'duration_unit', politica.unidad_tiempo,
            'permitted', true, 'valid_from', politica.vigencia_inicio, 'valid_until', politica.vigencia_fin
        );

        INSERT INTO public.solicitud_de_reserva (
            id_solicitante, id_unidad_fisica, fecha_reserva, fecha_expiracion,
            uso_previsto, estado, fecha_solicitud
        ) VALUES (
            titular.id_solicitante, unidad.id_unidad_fisica, inicio, vencimiento,
            unidad.uso, 'ATENDIDA', solicitud_fecha
        ) RETURNING id_solicitud INTO solicitud_id;

        INSERT INTO public.registro_de_reserva (
            id_solicitud, id_solicitante, id_unidad_fisica, fecha_reserva, fecha_expiracion, estado
        ) VALUES (
            solicitud_id, titular.id_solicitante, unidad.id_unidad_fisica,
            inicio, vencimiento, 'ATENDIDA'
        ) RETURNING id_reserva INTO reserva_id;

        INSERT INTO public.prestamo_aprobado_de_reserva (id_reserva, fecha_aprobacion, fecha_inicio, fecha_fin)
        VALUES (reserva_id, inicio, inicio_local::date, fin_local::date + 1)
        RETURNING id_prestamo_aprobado INTO aprobacion_id;

        INSERT INTO public.prestamo (
            id_solicitante, id_administrador, id_unidad_fisica, id_solicitud_origen,
            id_prestamo_aprobado, fecha_inicio, fecha_vencimiento, modalidad_uso,
            condicion_entrega, accesorios_entregados, politica_aplicada, estado, fecha_registro
        ) VALUES (
            titular.id_solicitante, administrador_id, unidad.id_unidad_fisica, solicitud_id,
            aprobacion_id, inicio, vencimiento, 'RETIRO', unidad.condicion,
            unidad.accesorios, politica_aplicada, 'ACTIVO', inicio
        ) RETURNING id_prestamo INTO prestamo_id;

        INSERT INTO public.entrega_del_prestamo (id_prestamo, fecha_entrega, observaciones)
        VALUES (prestamo_id, inicio, marca);
        INSERT INTO public.registro_bienes_fisicos_prestamo (id_prestamo, id_unidad_fisica, fecha_registro)
        VALUES (prestamo_id, unidad.id_unidad_fisica, inicio);
        UPDATE public.unidad_fisica SET estado = 'PRESTADA'
        WHERE id_unidad_fisica = unidad.id_unidad_fisica;

        WITH eventos AS (
            INSERT INTO public.registro_auditoria (
                id_cuenta, id_tipo_evento, tipo_actor, accion, tipo_entidad, id_entidad,
                resultado, descripcion, fecha
            )
            SELECT e.cuenta, tipo_evento_id, 'USUARIO', e.accion, e.entidad, e.id::text,
                'OK', json_build_object('politica', politica_aplicada, 'origen', marca)::text, e.fecha
            FROM (VALUES
                (titular.id_cuenta, 'RESERVA_SOLICITADA', 'SolicitudDeReserva', solicitud_id, solicitud_fecha),
                (cuenta_admin_id, 'RESERVA_CONFIRMADA', 'SolicitudDeReserva', solicitud_id, confirmacion_fecha),
                (cuenta_admin_id, 'PRESTAMO_ENTREGADO', 'Prestamo', prestamo_id, inicio)
            ) AS e(cuenta, accion, entidad, id, fecha)
            RETURNING id_registro, accion
        )
        INSERT INTO public.historial_de_cambios (id_registro, descripcion)
        SELECT id_registro, accion FROM eventos;

        creados := creados + 1;
    END LOOP;

    IF creados <> 7 THEN
        RAISE EXCEPTION 'Se necesitan las siete unidades prestables y disponibles de la lista';
    END IF;
END;
$alta_prestamos$;
