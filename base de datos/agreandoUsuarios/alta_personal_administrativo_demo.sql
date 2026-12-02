-- Tres perfiles ficticios de personal administrativo para la demo universitaria.
-- El rol base no otorga atribución administrativa sobre el sistema.
-- Los DNI y correos son de demostración; los correos no se han verificado.

DO $alta_personal$
DECLARE
    personal record;
    persona_id bigint;
    cuenta_id bigint;
    solicitante_id bigint;
    tipo_evento_id bigint;
    evento_id bigint;
BEGIN
    IF current_database() <> 'epcc_prestamos_demo' THEN
        RAISE EXCEPTION 'Esta carga solo se permite en epcc_prestamos_demo';
    END IF;

    SELECT id_tipo_evento INTO STRICT tipo_evento_id
    FROM public.tipo_de_evento
    WHERE nombre_tipo_evento = 'OPERACION';

    FOR personal IN
        SELECT * FROM (VALUES
            ('Elena', 'Soto Vera', '79426031', 'esotov', 'EPCC-ADM-01',
             'Asistente de secretaría', '$argon2id$v=19$m=65536,t=3,p=4$OrfCjHeYUKSS17aU+MEWKQ$mWXZQfdOaetXXPVCmYeDdpA2wJLpyIu1ZxGStGNHuaI'),
            ('Diego', 'Paredes Luna', '79426032', 'dparedesl', 'EPCC-ADM-02',
             'Auxiliar de logística', '$argon2id$v=19$m=65536,t=3,p=4$jJ2xjfUZPOfRqc1R7hYlnQ$eGM9wmRws5ajHBRpa1lyy2ome7wDnh9nB3e0q/7Q5pY'),
            ('Camila', 'Rivas Montes', '79426033', 'crivasm', 'EPCC-ADM-03',
             'Asistente de archivo', '$argon2id$v=19$m=65536,t=3,p=4$Qd9NCpqJJsoVjlKYYeMe1Q$AGay6KuTV5LDyoceKYSR0ts6CuhMX2xhHK5CLciqyCc')
        ) AS filas(nombres, apellidos, dni, usuario, codigo, cargo, contrasena_hash)
    LOOP
        INSERT INTO public.persona (
            nombres, apellidos, tipo_documento, documento_identidad, correo, activo, rol,
            afiliacion, fecha_inicio
        ) VALUES (
            personal.nombres, personal.apellidos, 'DNI', personal.dni,
            personal.usuario || '@unsa.edu.pe', true, 'PERSONAL_ADMINISTRATIVO', 'EPCC',
            (CURRENT_TIMESTAMP AT TIME ZONE 'America/Lima')::date
        ) RETURNING id_persona INTO persona_id;

        INSERT INTO public.cuenta (id_persona, nombre_usuario, contrasena_hash, estado, version_sesion)
        VALUES (persona_id, personal.usuario, personal.contrasena_hash, 'activa', 0)
        RETURNING id_cuenta INTO cuenta_id;

        INSERT INTO public.solicitante (id_persona, id_cuenta)
        VALUES (persona_id, cuenta_id)
        RETURNING id_solicitante INTO solicitante_id;

        INSERT INTO public.solicitante_personal_administrativo (
            id_solicitante, id_persona, codigo_personal, departamento, cargo
        ) VALUES (
            solicitante_id, persona_id, personal.codigo, 'EPCC', personal.cargo
        );

        INSERT INTO public.registro_auditoria (
            id_tipo_evento, tipo_actor, accion, tipo_entidad, id_entidad, resultado, descripcion
        ) VALUES (
            tipo_evento_id, 'PROCESO_AUTOMATICO', 'PERSONA_REGISTRADA', 'Persona', persona_id::text,
            'OK', '{"origen":"personal_administrativo_demo"}'
        ) RETURNING id_registro INTO evento_id;

        INSERT INTO public.historial_de_cambios (id_registro, descripcion)
        VALUES (evento_id, 'PERSONA_REGISTRADA');
    END LOOP;
END;
$alta_personal$;
