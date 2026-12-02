-- Inventario ficticio para las prácticas de Ciencia de la Computación de la EPCC.
-- Registra 30 unidades, sus fichas, ubicaciones y políticas iniciales de préstamo.
-- Las ubicaciones, fechas y números de serie de ejemplo no son datos patrimoniales.
-- Ejecutar con psql -X -v ON_ERROR_STOP=1 sobre epcc_prestamos_demo ya inicializada.

DO $alta_inventario$
DECLARE
    tipo record;
    politica record;
    articulo record;
    categoria text;
    tipo_id bigint;
    tipos_nuevos bigint[] := '{}';
    categoria_id bigint;
    politica_id bigint;
    responsable_id bigint;
    tipo_evento_id bigint;
    bien_id bigint;
    ficha_id bigint;
    unidad_id bigint;
    numero integer;
    sufijo text;
    codigo text;
    nombre_politica text;
    unidades_creadas integer := 0;
BEGIN
    IF current_database() <> 'epcc_prestamos_demo' THEN
        RAISE EXCEPTION 'Esta carga solo se permite en epcc_prestamos_demo';
    END IF;

    -- Cada ficha necesita un solicitante responsable; se usa un administrador activo de la demo.
    SELECT s.id_solicitante INTO responsable_id
    FROM public.administrador a
    JOIN public.cuenta c USING (id_cuenta)
    JOIN public.persona p USING (id_persona)
    JOIN public.solicitante s USING (id_persona, id_cuenta)
    WHERE p.activo AND c.estado = 'activa'
    ORDER BY c.id_cuenta
    LIMIT 1;
    IF responsable_id IS NULL THEN
        RAISE EXCEPTION 'La demo debe tener un administrador activo con perfil de solicitante';
    END IF;

    SELECT id_tipo_evento INTO STRICT tipo_evento_id
    FROM public.tipo_de_evento WHERE nombre_tipo_evento = 'OPERACION';

    -- Se usan tipos propios de esta carga para no reemplazar reglas del catálogo anterior.
    FOR tipo IN
        SELECT * FROM (VALUES
            ('Periféricos de cómputo', ARRAY['Teclados y ratones', 'Cámaras USB']),
            ('Conectividad y redes', ARRAY['Adaptadores de red', 'Cableado de red', 'Equipos de red']),
            ('Electrónica didáctica', ARRAY['Placas programables', 'Montaje de circuitos', 'Medición']),
            ('Herramientas de laboratorio', ARRAY['Herramientas manuales']),
            ('Bibliografía de computación', ARRAY['Algoritmos y programación', 'Sistemas operativos'])
        ) AS clasificacion(nombre, categorias)
    LOOP
        INSERT INTO public.tipo_de_bien (nombre_tipo_bien, prestable, activo)
        VALUES (tipo.nombre, true, true)
        RETURNING id_tipo_bien INTO tipo_id;
        tipos_nuevos := array_append(tipos_nuevos, tipo_id);

        FOREACH categoria IN ARRAY tipo.categorias LOOP
            INSERT INTO public.categoria_del_bien (id_tipo_bien, nombre_categoria, activo)
            VALUES (tipo_id, categoria, true);
        END LOOP;

        -- Mismos límites iniciales que la aplicación al crear un tipo prestable.
        FOR politica IN
            SELECT * FROM (VALUES ('ESTUDIANTE', 3), ('DOCENTE', 7)) AS limites(rol, dias)
        LOOP
            nombre_politica := 'Política inicial: ' || lower(politica.rol);
            INSERT INTO public.politicas_del_prestamo (
                nombre_politica, tipo_solicitante, id_tipo_bien, numero_version,
                cantidad_maxima_bienes, tiempo_maximo_prestamo, tiempo_maximo_prorroga,
                unidad_tiempo, modalidades_permitidas, requiere_vigencia_academica,
                requiere_garantia, permite_prorroga, cantidad_maxima_prorrogas, tolerancia_minutos,
                multa_diaria, vigencia_inicio, activo
            ) VALUES (
                nombre_politica, politica.rol, tipo_id, 1, 2, politica.dias, 0,
                'DIAS', '["RETIRO","EN_SITIO"]'::json, false, false, false, 0, 0, 0,
                TIMESTAMPTZ '1970-01-01 00:00:00+00', true
            ) RETURNING id_politica INTO politica_id;

            INSERT INTO public.reglas_del_prestamo (
                id_tipo_bien, tipo_solicitante, cantidad_maxima_prestamos,
                cantidad_maxima_bienes, permitido
            ) VALUES (tipo_id, politica.rol, 2, 2, true);

            INSERT INTO public.version_de_la_politica (id_politica, contenido)
            VALUES (
                politica_id, json_build_object(
                    'policy_id', politica_id::text, 'version', 1, 'role', politica.rol,
                    'item_type_id', tipo_id::text, 'name', nombre_politica, 'max_units', 2,
                    'max_duration', politica.dias, 'duration_unit', 'DIAS', 'permitted', true,
                    'valid_from', '1970-01-01T00:00:00+00:00', 'valid_until', NULL
                )::text
            );
        END LOOP;
    END LOOP;

    FOR articulo IN
        SELECT * FROM (VALUES
            (1, 3, 'TEC-USB', 'Teclado USB con cable', 'Teclados y ratones', 'Laboratorio de cómputo EPCC',
             'Usado, operativo', ARRAY[]::text[], DATE '2022-03-15',
             'Teclado de membrana con distribución en español para prácticas de programación.'),
            (4, 3, 'RAT-USB', 'Ratón óptico USB', 'Teclados y ratones', 'Laboratorio de cómputo EPCC',
             'Usado, operativo', ARRAY[]::text[], DATE '2022-03-15',
             'Ratón básico con cable para los puestos compartidos.'),
            (7, 2, 'CAM-WEB', 'Cámara web USB 720p', 'Cámaras USB', 'Laboratorio de cómputo EPCC',
             'Operativa', ARRAY['Soporte de pinza'], DATE '2023-08-14',
             'Cámara sencilla para captura de imagen y prácticas introductorias de visión por computador.'),
            (9, 2, 'ADAP-ETH', 'Adaptador USB a Ethernet', 'Adaptadores de red', 'Laboratorio de redes EPCC',
             'Bueno', ARRAY[]::text[], DATE '2024-03-18',
             'Adaptador RJ45 de 100 Mbps para equipos de aula sin puerto de red.'),
            (11, 3, 'CABLE-ETH', 'Cable Ethernet Cat 5e de 3 m', 'Cableado de red', 'Laboratorio de redes EPCC',
             'Bueno, verificado', ARRAY[]::text[], DATE '2024-03-18',
             'Cable RJ45 para prácticas de conexión entre computadoras y conmutadores.'),
            (14, 2, 'CONM-ETH', 'Conmutador Ethernet de 5 puertos', 'Equipos de red', 'Laboratorio de redes EPCC',
             'Usado, operativo', ARRAY['Adaptador de corriente'], DATE '2022-08-22',
             'Equipo no administrable de 100 Mbps para redes locales pequeñas de práctica.'),
            (16, 1, 'PROB-RJ45', 'Probador de cable RJ45', 'Equipos de red', 'Laboratorio de redes EPCC',
             'Operativo', ARRAY['Módulo remoto'], DATE '2023-04-10',
             'Probador de continuidad y orden de hilos para cableado de red.'),
            (17, 3, 'ARDUINO-UNO', 'Placa compatible con Arduino Uno', 'Placas programables', 'Laboratorio de cómputo EPCC',
             'Operativa', ARRAY['Cable USB A-B'], DATE '2024-08-26',
             'Placa ATmega328P para ejercicios de entradas, salidas y programación de microcontroladores.'),
            (20, 2, 'PROTO-830', 'Protoboard de 830 puntos', 'Montaje de circuitos', 'Laboratorio de cómputo EPCC',
             'Buena', ARRAY['Juego de cables puente'], DATE '2024-08-26',
             'Base para montar circuitos didácticos sin soldadura.'),
            (22, 2, 'MULT-DIG', 'Multímetro digital básico', 'Medición', 'Laboratorio de cómputo EPCC',
             'Operativo', ARRAY['Punta roja', 'Punta negra'], DATE '2023-09-04',
             'Instrumento para medir tensión y continuidad en circuitos didácticos de baja tensión.'),
            (24, 2, 'DEST-PREC', 'Juego de destornilladores de precisión', 'Herramientas manuales', 'Laboratorio de cómputo EPCC',
             'Usado, completo', ARRAY['Estuche'], DATE '2022-10-17',
             'Juego manual para abrir carcasas y realizar mantenimiento básico de equipos.'),
            (26, 1, 'PINZA-PF', 'Pinza de punta fina', 'Herramientas manuales', 'Laboratorio de cómputo EPCC',
             'Buena', ARRAY[]::text[], DATE '2022-10-17',
             'Herramienta para sujetar conectores y doblar terminales sin alimentación eléctrica.'),
            (27, 2, 'MAN-ALG', 'Manual de algoritmos y estructuras de datos', 'Algoritmos y programación', 'Biblioteca EPCC',
             'Usado, completo', ARRAY[]::text[], DATE '2019-08-12',
             'Material de consulta para listas, árboles, búsquedas y ordenamiento.'),
            (29, 1, 'GUIA-C', 'Guía práctica de programación en C', 'Algoritmos y programación', 'Biblioteca EPCC',
             'Usada, completa', ARRAY[]::text[], DATE '2020-03-09',
             'Ejercicios impresos de arreglos, punteros, archivos y depuración.'),
            (30, 1, 'MAN-SO', 'Manual introductorio de sistemas operativos', 'Sistemas operativos', 'Biblioteca EPCC',
             'Usado, completo', ARRAY[]::text[], DATE '2020-03-09',
             'Material de consulta sobre procesos, memoria y sistemas de archivos.')
        ) AS catalogo(
            primer_numero, cantidad, prefijo, nombre, categoria, ubicacion, condicion, accesorios,
            fecha_adquisicion, descripcion
        )
    LOOP
        SELECT id_categoria INTO STRICT categoria_id FROM public.categoria_del_bien
        WHERE id_tipo_bien = ANY(tipos_nuevos) AND nombre_categoria = articulo.categoria;

        -- El esquema exige una ficha por unidad, incluso para ejemplares del mismo bien.
        FOR numero IN articulo.primer_numero .. articulo.primer_numero + articulo.cantidad - 1 LOOP
            sufijo := lpad((numero - articulo.primer_numero + 1)::text, 3, '0');
            codigo := articulo.prefijo || '-' || sufijo;

            INSERT INTO public.bien (id_categoria, nombre_bien, descripcion, caracteristicas)
            VALUES (categoria_id, articulo.nombre, articulo.descripcion, '{}'::json)
            RETURNING id_bien INTO bien_id;

            INSERT INTO public.ficha_de_bien (id_bien, id_solicitante, activo)
            VALUES (bien_id, responsable_id, true)
            RETURNING id_ficha INTO ficha_id;

            INSERT INTO public.unidad_fisica (
                id_ficha, codigo_inventario, numero_serie, ubicacion_actual, responsable_custodia,
                condicion, accesorios, fecha_adquisicion, estado
            ) VALUES (
                ficha_id, codigo, (6832419073 + 7919 * numero)::text,
                articulo.ubicacion, 'Personal de ' || articulo.ubicacion, articulo.condicion,
                to_json(articulo.accesorios), articulo.fecha_adquisicion, 'DISPONIBLE'
            ) RETURNING id_unidad_fisica INTO unidad_id;

            INSERT INTO public.ubicacion_del_bien (id_unidad_fisica, ubicacion)
            VALUES (unidad_id, articulo.ubicacion);

            WITH eventos AS (
                INSERT INTO public.registro_auditoria (
                    id_tipo_evento, tipo_actor, accion, tipo_entidad, id_entidad, resultado, descripcion
                )
                SELECT tipo_evento_id, 'PROCESO_AUTOMATICO', alta.accion, alta.entidad, alta.id::text,
                    'OK', json_build_object('origen', 'inventario_epcc_demo', 'codigo', codigo)::text
                FROM (VALUES
                    ('FICHA_BIEN_CREADA', 'FichaDeBien', ficha_id),
                    ('UNIDAD_FISICA_CREADA', 'UnidadFisica', unidad_id)
                ) AS alta(accion, entidad, id)
                RETURNING id_registro, accion
            )
            INSERT INTO public.historial_de_cambios (id_registro, descripcion)
            SELECT id_registro, accion FROM eventos;

            unidades_creadas := unidades_creadas + 1;
        END LOOP;
    END LOOP;

    IF unidades_creadas <> 30 THEN
        RAISE EXCEPTION 'Se esperaban 30 unidades, se intentó crear %', unidades_creadas;
    END IF;
END;
$alta_inventario$;
