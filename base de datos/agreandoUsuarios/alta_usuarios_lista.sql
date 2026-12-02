-- Lista.csv: 48 estudiantes y 12 docentes, sin atribución administrativa.
-- Uso local: psql -X -v ON_ERROR_STOP=1 -U epcc_demo -d epcc_prestamos_demo -f este_archivo.sql
-- Contiene nombres del padrón y hashes Argon2id con sal independiente.
-- El CSV solo trae nombres, apellidos y rol. Los DNI, CUI y códigos son ficticios.
-- Las direcciones @unsa.edu.pe se construyen a partir del usuario; no están verificadas.
-- Una colisión de usuario o identificador revierte el alta completa.

DO $padron$
DECLARE
    participante record;
    persona_id bigint;
    cuenta_id bigint;
    solicitante_id bigint;
    tipo_evento_id bigint;
    evento_id bigint;
    es_estudiante boolean;
BEGIN
    IF current_database() <> 'epcc_prestamos_demo' THEN
        RAISE EXCEPTION 'El padrón solo se puede cargar en epcc_prestamos_demo';
    END IF;

    SELECT id_tipo_evento INTO STRICT tipo_evento_id
    FROM public.tipo_de_evento
    WHERE nombre_tipo_evento = 'OPERACION';

    FOR participante IN
        SELECT * FROM (VALUES
        ('JESUS ALBERTO', 'ALFARO BUIZA', 'ESTUDIANTE', 'jalfarob', '25942278', '20268493', '$argon2id$v=19$m=65536,t=3,p=4$NxEXf5XarFx2jU+1tzqB5Q$A1YxafL/jM2AKJoD93405TvaU0fRDNkAkaDN4DFa/l0'),
        ('MARCO ANTONIO', 'ARMENDARIZ PAREDES', 'ESTUDIANTE', 'marmendarizp', '16110684', '20262893', '$argon2id$v=19$m=65536,t=3,p=4$DriJOM75Gcq+PaIFqhSmrw$a0ECVdsMAOuiJT5gpNAt9aNNXTzinYkIS5oZ+fJESaY'),
        ('ALBERT GUSSEPE', 'BLANCO CANA', 'ESTUDIANTE', 'ablancoc', '37786449', '20262875', '$argon2id$v=19$m=65536,t=3,p=4$VpJPBjldiX3ej0ijUlKwgw$Ss02dHESxcMO427gkAlPbwXMVW/4UfDRN1xJWQNBoWQ'),
        ('KARINA PAOLA', 'CALCINA CHUQUIPALLA', 'ESTUDIANTE', 'kcalcinac', '80153290', '20264209', '$argon2id$v=19$m=65536,t=3,p=4$hstDaZgrlTTaB0u8tNzx+g$inRaiWCFDw49w1TjuJADwANVnvJ+G8fE0oF7TxKJGmY'),
        ('DIEGO', 'CANQUI ECOS', 'ESTUDIANTE', 'dcanquie', '83862695', '20260743', '$argon2id$v=19$m=65536,t=3,p=4$g8zMsNXEW8VCT9iDaqqd3g$9NTiS0fkuT0BPHClowO3HX+jSNpn/65lw+LExDqTPLY'),
        ('ANDERSON SAMUEL', 'CARPIO CHURA', 'ESTUDIANTE', 'acarpioc', '93372333', '20268479', '$argon2id$v=19$m=65536,t=3,p=4$J6DbUlxWj0Cs/s+9AmYVHA$cFplOaGEGcRv5hYGoKwYpaS+hAKsWb+YNtd3DLc7ja4'),
        ('MOISES ROBERT', 'CCASO IDME', 'ESTUDIANTE', 'mccasoi', '62931377', '20266978', '$argon2id$v=19$m=65536,t=3,p=4$ltGlSi2a7HnLVyK5+txG4w$Y6rt8JVLSEbE8EBOwZbjTCSyLiSmG028tXEL8JvMN+A'),
        ('ELYUD EDGAR', 'CHAYÑA CALCINA', 'ESTUDIANTE', 'echaynac', '48986385', '20266528', '$argon2id$v=19$m=65536,t=3,p=4$g6mkTU9SWn/D4zfBPQ9Rhw$l1SloHVn3IAP8SGEJU6i6BBSCM1PGKkIF8OgosJJPiQ'),
        ('LUIS ANTONIO', 'CHIPANA CHURA', 'ESTUDIANTE', 'lchipanac', '38966963', '20268118', '$argon2id$v=19$m=65536,t=3,p=4$CN4d8obC37n4ut+Js7g7jQ$9KDRRMydTGpWRwxUpX6PLopx9hycEYW2EhFnF75yyDA'),
        ('ALDAIR DANIEL', 'CONDORI ATAUCURI', 'ESTUDIANTE', 'acondoria', '68215509', '20265261', '$argon2id$v=19$m=65536,t=3,p=4$DvSQjGtHKYN3Rqoh9njGng$muwIkkAhGeqTuOiGW0nRJU/QHYjEXfgLRwdxhwx3AVY'),
        ('EMILIO ALEJANDRO', 'CONDORI PALLARDEL', 'ESTUDIANTE', 'econdorip', '70886642', '20265891', '$argon2id$v=19$m=65536,t=3,p=4$WrqTdS5rd90YenELGChA1g$uNc8rF5TqCpSOcFdCaCzb9mtsE1Be/3tqMUPGSYxmh8'),
        ('STEPHANO GIAN PIERRE', 'DELGADO CHAVEZ', 'ESTUDIANTE', 'sdelgadoc', '89778421', '20268426', '$argon2id$v=19$m=65536,t=3,p=4$5XRGT3lKM3BFLClRzZpVdw$zaKkl7DVBeZg32gSri/XE5wnbBBXxq7xrPpw56SlFnU'),
        ('MAURICIO ALEJANDRO', 'FARFAN HUAYTA', 'ESTUDIANTE', 'mfarfanh', '58638762', '20263414', '$argon2id$v=19$m=65536,t=3,p=4$csKEosMs6eK3g28sOcfNZQ$s76+7pskyF0UPFvPU8/qlQ01UBuw1wpQ7NiFUbzS92g'),
        ('FERNANDO ANTONIO', 'GAMA LLICAHUA', 'ESTUDIANTE', 'fgamal', '91555221', '20267360', '$argon2id$v=19$m=65536,t=3,p=4$nUnJY0qgNS/UpNM/2BW5Ag$Bg+Q8tKk2C/g/FRg0l1TfOfQiNK+fvxDtKZ2CTxXUOI'),
        ('CARLOS ENRIQUE', 'GUTIERREZ CASTILLA', 'ESTUDIANTE', 'cgutierrezc', '89529453', '20268387', '$argon2id$v=19$m=65536,t=3,p=4$/zDv1MfR7hzoiC8mp9eiGA$hzmAwNwH4PiIy2DtDJ9lI8fVXQmt6VJRT/Cjv0QuJB0'),
        ('JOHAN DIEGO', 'HUAMANI SABINA', 'ESTUDIANTE', 'jhuamanis', '68560921', '20261449', '$argon2id$v=19$m=65536,t=3,p=4$ROsRIJj27R43+8YmxTV7Hg$q+vUZEWlrapjOzhmNF23YZdqQM0fClgSfp0CBsC1Yq4'),
        ('ESTRELLA DE JESÚS EMILIA FABIANA', 'HUARSAYA MÁRQUEZ', 'ESTUDIANTE', 'ehuarsayam', '47790728', '20264421', '$argon2id$v=19$m=65536,t=3,p=4$ewHGoRbV1GhD22C2Qilppg$pzzUg/ZH1pv8qfUqzgbdveqItq9X5pSWR/kusXiNBcU'),
        ('LIZZY ARLETTE', 'HUAYHUA PEREZ', 'ESTUDIANTE', 'lhuayhuap', '72503798', '20266809', '$argon2id$v=19$m=65536,t=3,p=4$hevLQUMVidxr/t82Ox8ZMw$g9Ql+vX0ow/a+zbrjsNYFCbF8IR2s/M6epCWKodorrM'),
        ('ROID NIRO', 'HUAYLLA GUZMAN', 'ESTUDIANTE', 'rhuayllag', '70784819', '20267477', '$argon2id$v=19$m=65536,t=3,p=4$uWLHX76oQPebH25bmSrY7Q$nDh8KWaIH0RXrdtNOkPReEOCSgfYzkDcC64Y9JGxMpI'),
        ('DAYSI', 'JARA ARISACA', 'ESTUDIANTE', 'djaraa', '73048796', '20264480', '$argon2id$v=19$m=65536,t=3,p=4$xKvEt23K/oBBJVgz47LU6Q$H/a6z1BVK6Aun7OOkEZ8RMRc8JiBCNag30K2Tak2EOE'),
        ('HELLEN GRACE', 'JUAN DE DIOS DELGADO', 'ESTUDIANTE', 'hjuandediosd', '81523376', '20267142', '$argon2id$v=19$m=65536,t=3,p=4$MJ8lWtGJWOUvNURnOfVxlg$78mORn766NtB4O127e29JnkVfJKjlraY2Pv9r/qCVIo'),
        ('NATALIE MARLENY', 'LAZO PAXI', 'ESTUDIANTE', 'nlazop', '47367021', '20269675', '$argon2id$v=19$m=65536,t=3,p=4$YiywNY8KdlH+oN/mUN3zVA$clDbCw7i7EhLJj65In6OetHeQdHZ4auZ4yUr+SuFLi4'),
        ('FERNANDO ENRIQUE', 'LLOSA MANCHEGO', 'ESTUDIANTE', 'fllosam', '64257877', '20265116', '$argon2id$v=19$m=65536,t=3,p=4$fKQoQE1tNOtjaoKDeU/HOQ$85aaIGloC7V8MZde0V/neM8xeUqrzLS1VDDRejVKUpg'),
        ('MARIANA VALERY', 'LUIS JIMENEZ', 'ESTUDIANTE', 'mluisj', '62025420', '20265872', '$argon2id$v=19$m=65536,t=3,p=4$sjdZd1vsPSfa+wKT/hszZA$TfWRMmKznJnGswXnGuWR5fBOJarsbSEfmjZm7FlwB3w'),
        ('DIEGO DE ALESSANDRO', 'MAMANI SALAZAR', 'ESTUDIANTE', 'dmamanis', '45053642', '20265307', '$argon2id$v=19$m=65536,t=3,p=4$0u8Mu56B8raO4qBJK2u2kQ$TFUDb2ADRKH93dnsZIj6DhOvDCYAiaAjjB3woWe2jA4'),
        ('LUIS FERNANDO', 'MORALES TACCA', 'ESTUDIANTE', 'lmoralest', '21146988', '20261401', '$argon2id$v=19$m=65536,t=3,p=4$7MOZtnoSWRqjnMQYlE84jA$HM+BkZelgbFSS5VHwRBtBrRqSgxjRuGKRBoG4eVG3tE'),
        ('NEILL ELVERTH', 'OLAZABAL CHAVEZ', 'ESTUDIANTE', 'nolazabalc', '17590234', '20264156', '$argon2id$v=19$m=65536,t=3,p=4$avMTQTfaFdALtQGE3zxYXA$fxv9zJ4xLtYtkB7QG7CteigMELzTwBEiO1Bq/7IYWDU'),
        ('ALVARO JOHAN', 'PANIBRA CHOCTAYA', 'ESTUDIANTE', 'apanibrac', '58645827', '20260203', '$argon2id$v=19$m=65536,t=3,p=4$LShsQIEj13CL1R6DSBiWmA$6EgudLo142yuPm0avuNfZfip6YSS+l4frEsCTsOl498'),
        ('JAVIER ALONZO', 'PEÑALVA HUMIRE', 'ESTUDIANTE', 'jpenalvah', '18875947', '20268421', '$argon2id$v=19$m=65536,t=3,p=4$PC/q2a5p+2hWbeeEztKIqw$B5RYzy7IP0hq+NhzIqKeYIUtrC1tix2lhsCJXMTKKaQ'),
        ('JESUS GUSTAVO', 'PEREZ VILLASANTE', 'ESTUDIANTE', 'jperezv', '38706648', '20265839', '$argon2id$v=19$m=65536,t=3,p=4$OCVfWl9S2dqE080DrsdE0Q$rYbECL9dRwhpVWv8oFXBDa8lkoRB8BM/73gz47KAiX0'),
        ('JUAN CARLOS', 'POSTIGO CABANA', 'ESTUDIANTE', 'jpostigoc', '88643349', '20266889', '$argon2id$v=19$m=65536,t=3,p=4$scgH9/rf7lpP0QBx10CveQ$wRIYuKzIsNQB69bxqwjZiFJmIYFbMY9dzfYdGwJpXrc'),
        ('CLAUDIA ROXANA', 'QUISOCALA CRUZ', 'ESTUDIANTE', 'cquisocalac', '95357726', '20267246', '$argon2id$v=19$m=65536,t=3,p=4$nxtLYt/+eG7mo9ipfNed5A$V6nfS1M49nmr1K9WzSDGyOUEnFuqtqhANA+ZIZfJyak'),
        ('SHARMELY YESENIA', 'QUISPE CHAVEZ', 'ESTUDIANTE', 'squispec', '76224856', '20269966', '$argon2id$v=19$m=65536,t=3,p=4$Dk16wOT4LaVr34hy7XOg7w$mu5JPdIE+4nKd9NH3Z6DUfs9IYCaJCYkBr4AbukpHdQ'),
        ('DAVID AUGUSTO', 'QUISPE LLOCCALLASI', 'ESTUDIANTE', 'dquispel', '59512310', '20260371', '$argon2id$v=19$m=65536,t=3,p=4$/XxZgze16M/tCt8D5ht5sg$fFXm0to72sNSiYbVzuCemwMEkwCv5A3P+obiKIRK+YQ'),
        ('ANGELO JOSUE', 'QUISPE SUAREZ', 'ESTUDIANTE', 'aquispes', '78333564', '20267353', '$argon2id$v=19$m=65536,t=3,p=4$US5IzQlgyPhaznVTrwgnhw$Vr8fosFvYpQbuSiEU8iS2z7BpAx13QABhlxUy3C04RQ'),
        ('JOB LORENZO', 'QUISPE TORREZ', 'ESTUDIANTE', 'jquispet', '40269041', '20267826', '$argon2id$v=19$m=65536,t=3,p=4$ueUBxgqtQiP/KZBU12ibTw$5iFHNgJQlEU89ibJ6pRZXaSxmfmu3+NxZTb7EE1tTRs'),
        ('LUIS ENRIQUE', 'RAMOS CHAMBI', 'ESTUDIANTE', 'lramosc', '48723187', '20268278', '$argon2id$v=19$m=65536,t=3,p=4$oh031eAZJXaeS3CmU0LcRw$M7MTRYfR4pGmX3fPyeIp3bVKuaM9UOden79XZ2oPUR0'),
        ('RODRIGO ABRAHAM', 'RAMOS MAMANI', 'ESTUDIANTE', 'rramosm', '97340555', '20262260', '$argon2id$v=19$m=65536,t=3,p=4$CUi6A1vCzcKrmEIFux6JwA$huZwzmKJWXx3BMJZGsjcNAfySdmHJn8mXJOsYGiFJoc'),
        ('OMAR JOAQUIN', 'RIVERA OLIVERA', 'ESTUDIANTE', 'oriverao', '43995543', '20262880', '$argon2id$v=19$m=65536,t=3,p=4$vaRkKP2Ly/PhAUnj9P3VjA$c2tK+DJ5SZv4/JY77OfOKxMa4lUAnIInb1ZUoD+5oCQ'),
        ('EDU ANDRE', 'SUCARI CCANSAYA', 'ESTUDIANTE', 'esucaric', '13191445', '20263178', '$argon2id$v=19$m=65536,t=3,p=4$cz1wYZjpagBhB5Nc3+/JLQ$AXVOojmj/IZPwbMTJI0QvcabraqofQj1cTclJtJGFdo'),
        ('CRISTHIAN LUIS', 'TAIPE HUANCA', 'ESTUDIANTE', 'ctaipeh', '78775526', '20269254', '$argon2id$v=19$m=65536,t=3,p=4$5YxKlJqGhI8q1ePrIEw+Gg$vIdWQqSQShT/MfE43irfSpKASaMtWkIABQsWdEqtN3A'),
        ('LIZETH ANGELICA', 'TITO VILCA', 'ESTUDIANTE', 'ltitov', '90006040', '20262962', '$argon2id$v=19$m=65536,t=3,p=4$0WjcBxcVAY13fNismQyWYA$UTkFnPP4VeYCRD6uyz5qSxLi9t+HAkmKPXa7ggsIeGs'),
        ('JHAIR ALEJANDRO', 'TORRES CHAVEZ', 'ESTUDIANTE', 'jtorresc', '77723344', '20261429', '$argon2id$v=19$m=65536,t=3,p=4$JZ+M6M0Dt/2GW15g/37K5A$xIcnrj0cRH5tGMcZeMEddsfkQVN9S05l0r1VuJN7bzk'),
        ('MICAELA BELEN', 'URIBE ZUÑIGA', 'ESTUDIANTE', 'muribez', '55653186', '20267187', '$argon2id$v=19$m=65536,t=3,p=4$KLAv8L83zGDTByXbVxlL9g$rKvrUft4afzX5j9rYJ+mS/eqHQpeU/lbal2nnLB8c2w'),
        ('RONALD REYNALDO', 'VALDEZ AGÜERO', 'ESTUDIANTE', 'rvaldeza', '28333728', '20263405', '$argon2id$v=19$m=65536,t=3,p=4$OFUlTd3Oj6cYGCYZaGK0vw$+e0pm/yJwR5HVv5cnSNnivk7vB8k65kxUAtQ0m+OVIw'),
        ('DIEGO MAURICIO', 'VILLANUEVA FLORES', 'ESTUDIANTE', 'dvillanuevaf', '80233873', '20268377', '$argon2id$v=19$m=65536,t=3,p=4$mSv4LwdgQNzc4MkmtOlT9A$wgxIDZC3aIX0fBqZJ/SZ14UYOocEdt2YlTGPEM9TpHs'),
        ('MARVING ALONZO', 'ZAMATA HUARACHA', 'ESTUDIANTE', 'mzamatah', '91241146', '20264318', '$argon2id$v=19$m=65536,t=3,p=4$HEgQ7IFzOAKOiCf7Db5xKA$cwxqOyuGuI9zUexbPQEZRHJsGhuRc5E6PqPcMh36Xbs'),
        ('EDUARDO JOSUE', 'ZELA QUISPE', 'ESTUDIANTE', 'ezelaq', '65001186', '20261403', '$argon2id$v=19$m=65536,t=3,p=4$55tX+7oC8t8yqluYo9/nCg$Z52HsnFM3PhfzW8Xn7cpBfLXAAeLI8xMNLtjeBw1GVg'),
        ('YESSENIA DEYSI', 'YARI RAMOS', 'DOCENTE', 'yyarir', '58704960', 'DOC-58704960', '$argon2id$v=19$m=65536,t=3,p=4$bugOM/kczl07Pb9R9qtlFw$0bXsm9AZJd0hfSfsAxbNGv8eOJGKuMpdb6Cl4K3xbEQ'),
        ('JUAN CARLOS', 'GUTIERREZ CACERES', 'DOCENTE', 'jgutierrezc', '48938576', 'DOC-48938576', '$argon2id$v=19$m=65536,t=3,p=4$OL82rTKRSwAmOgrCzb72Mg$jkr39FOW6pfqrFdCGZWJmKpp7/H2Ttvjal7brtjP1F4'),
        ('ANA MARIA', 'CUADROS VALDIVIA', 'DOCENTE', 'acuadrosv', '80731960', 'DOC-80731960', '$argon2id$v=19$m=65536,t=3,p=4$Qi5oDjLyiBpPdXxsF68JaQ$TwubSZuOn0/Eo+6tUDb4yQde+YfAyRtu5ovAllB/WDg'),
        ('CRISTIAN JOSE', 'LOPEZ DEL ALAMO', 'DOCENTE', 'clopezd', '55919877', 'DOC-55919877', '$argon2id$v=19$m=65536,t=3,p=4$UVSZXkT0GPTS9SawCqOasw$Vk0IC6JtudD5LxqAirAxBYk8sgRhtIHcHZqfPHGZMPk'),
        ('EDWARD', 'HINOJOSA CARDENAS', 'DOCENTE', 'ehinojosac', '11003128', 'DOC-11003128', '$argon2id$v=19$m=65536,t=3,p=4$+pAp70q28TjLmVBoTP7AYw$vdZY0doE++GZwyyvFrA0rYk+1DHRouePmYk2VsYaX5A'),
        ('ELIANA MARIA', 'ADRIAZOLA HERRERA', 'DOCENTE', 'eadriazolah', '45244926', 'DOC-45244926', '$argon2id$v=19$m=65536,t=3,p=4$MnyRrfPoCqG1jMwC4iYiOw$U38cJx49YaA7myTW0+N8rLXIk5nHVvO3qeJJusV1zP0'),
        ('FRANCI', 'SUNI LOPEZ', 'DOCENTE', 'fsunil', '53273220', 'DOC-53273220', '$argon2id$v=19$m=65536,t=3,p=4$TrKxwdoXqQ1iGikARyQ6lg$77kiS2StLhjXqvuVeib9/jYEC4RsgS8R7R+bVzrehXE'),
        ('WILBER ROBERTO', 'RAMOS LOVON', 'DOCENTE', 'wramosl', '47894559', 'DOC-47894559', '$argon2id$v=19$m=65536,t=3,p=4$h9EJywhX2CpK/SNH+ySyZg$4VwD7xGsj0FEOD6+q8wsgzeFz1iYls3Ugk/9NDFxNjQ'),
        ('ROXANA', 'FLORES QUISPE', 'DOCENTE', 'rfloresq', '30352466', 'DOC-30352466', '$argon2id$v=19$m=65536,t=3,p=4$RxJ0Ct30GhjLs5rPHw2pWQ$IClV2UKpx9cUbdjT2+BCs0cZmOaeB+EF3SbFDbWJ0DQ'),
        ('ALVARO HENRY', 'MAMANI ALIAGA', 'DOCENTE', 'amamania', '32806881', 'DOC-32806881', '$argon2id$v=19$m=65536,t=3,p=4$hvkQlwxzM4viRWerDxHnQw$+dPG92vZRpnq6YvB3OodNQSeek0U5zQMlUAg0bC+LBc'),
        ('YUBER ELMER', 'VELAZCO PAREDES', 'DOCENTE', 'yvelazcop', '74110716', 'DOC-74110716', '$argon2id$v=19$m=65536,t=3,p=4$vHzBAikSCaqJxcA9nje4ZA$f2D7+xlZUUSlaih5XrvNSrSXUJ9AiGPQ/g14Y+GitgA'),
        ('EDGAR', 'SARMIENTO CALISAYA', 'DOCENTE', 'esarmientoc', '42239009', 'DOC-42239009', '$argon2id$v=19$m=65536,t=3,p=4$pddnA0VWIiVxeVuujOOmxA$t7104RWj4t5BQeZkrt1w6til8tRX1Pm7rnOe7j6NPp8')
        ) AS filas(nombres, apellidos, rol, usuario, dni, codigo, contrasena_hash)
    LOOP
        es_estudiante := participante.rol = 'ESTUDIANTE';
        INSERT INTO public.persona (
            nombres, apellidos, cui, tipo_documento, documento_identidad,
            correo, activo, rol, afiliacion, fecha_inicio
        ) VALUES (
            participante.nombres, participante.apellidos,
            CASE WHEN es_estudiante THEN participante.codigo END,
            'DNI', participante.dni, participante.usuario || '@unsa.edu.pe',
            true, participante.rol, 'EPCC', (CURRENT_TIMESTAMP AT TIME ZONE 'America/Lima')::date
        ) RETURNING id_persona INTO persona_id;

        INSERT INTO public.cuenta (id_persona, nombre_usuario, contrasena_hash, estado, version_sesion)
        VALUES (persona_id, participante.usuario, participante.contrasena_hash, 'activa', 0)
        RETURNING id_cuenta INTO cuenta_id;

        INSERT INTO public.solicitante (id_persona, id_cuenta)
        VALUES (persona_id, cuenta_id)
        RETURNING id_solicitante INTO solicitante_id;

        IF es_estudiante THEN
            INSERT INTO public.solicitante_estudiante (
                id_solicitante, id_persona, codigo_universitario, programa_academico, semestre
            ) VALUES (
                solicitante_id, persona_id, participante.codigo, 'Ciencia de la Computación', 6
            );
        ELSE
            INSERT INTO public.solicitante_docente (
                id_solicitante, id_persona, codigo_docente, especialidad, departamento, cargo
            ) VALUES (
                solicitante_id, persona_id, participante.codigo, 'Sin especificar', 'EPCC', 'Docente'
            );
        END IF;

        INSERT INTO public.registro_auditoria (
            id_tipo_evento, tipo_actor, accion, tipo_entidad, id_entidad, resultado, descripcion
        ) VALUES (
            tipo_evento_id, 'PROCESO_AUTOMATICO', 'PERSONA_REGISTRADA', 'Persona', persona_id::text,
            'OK', '{"origen":"lista_demo","archivo":"Lista.csv"}'
        ) RETURNING id_registro INTO evento_id;

        INSERT INTO public.historial_de_cambios (id_registro, descripcion)
        VALUES (evento_id, 'PERSONA_REGISTRADA');
    END LOOP;
END;
$padron$;
