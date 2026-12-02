-- Renombra los 30 ejemplares de una demo ya cargada, sin cambiar su serie o historial.
-- Ejecutar con psql -X -v ON_ERROR_STOP=1 sobre epcc_prestamos_demo.
-- Las instalaciones nuevas ya reciben estos códigos con alta_inventario_epcc_demo.sql.

DO $actualizar_codigos$
DECLARE
    ejemplar record;
    actualizados integer := 0;
BEGIN
    IF current_database() <> 'epcc_prestamos_demo' THEN
        RAISE EXCEPTION 'Esta actualización solo se permite en epcc_prestamos_demo';
    END IF;

    FOR ejemplar IN
        SELECT 'EPCC-AULA-' || lpad(numero::text, 3, '0') AS anterior,
               grupo.prefijo || '-' || lpad((numero - grupo.primero + 1)::text, 3, '0') AS nuevo,
               (6832419073 + 7919 * numero)::text AS serie
        FROM (VALUES
            (1, 3, 'TEC-USB'),
            (4, 3, 'RAT-USB'),
            (7, 2, 'CAM-WEB'),
            (9, 2, 'ADAP-ETH'),
            (11, 3, 'CABLE-ETH'),
            (14, 2, 'CONM-ETH'),
            (16, 1, 'PROB-RJ45'),
            (17, 3, 'ARDUINO-UNO'),
            (20, 2, 'PROTO-830'),
            (22, 2, 'MULT-DIG'),
            (24, 2, 'DEST-PREC'),
            (26, 1, 'PINZA-PF'),
            (27, 2, 'MAN-ALG'),
            (29, 1, 'GUIA-C'),
            (30, 1, 'MAN-SO')
        ) AS grupo(primero, cantidad, prefijo)
        CROSS JOIN LATERAL generate_series(grupo.primero, grupo.primero + grupo.cantidad - 1)
            AS serie_inventario(numero)
        ORDER BY numero
    LOOP
        -- La serie de la carga identifica el ejemplar aunque su código ya se haya actualizado.
        UPDATE public.unidad_fisica
        SET codigo_inventario = ejemplar.nuevo
        WHERE codigo_inventario = ejemplar.anterior AND numero_serie = ejemplar.serie;

        IF FOUND THEN
            actualizados := actualizados + 1;
        ELSIF NOT EXISTS (
            SELECT 1 FROM public.unidad_fisica
            WHERE codigo_inventario = ejemplar.nuevo AND numero_serie = ejemplar.serie
        ) THEN
            RAISE EXCEPTION 'No se encontró el ejemplar esperado para % / %',
                ejemplar.anterior, ejemplar.nuevo;
        END IF;
    END LOOP;

    RAISE NOTICE 'Códigos de inventario actualizados: %', actualizados;
END;
$actualizar_codigos$;
