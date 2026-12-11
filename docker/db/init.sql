-- Tablas silver del contrato de datos v1.0 (contrato/datos.md, sección 4).
-- Las tablas gold (features_solvencia, features_casos) las crea Spark.
-- Carga: TRUNCATE ... CASCADE y después INSERT. Nunca to_sql con if_exists="replace".

-- Dominios compartidos para que las categorías se definan una sola vez.
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'ccaa_t') THEN
        CREATE DOMAIN public.ccaa_t AS VARCHAR(20) CHECK (VALUE IN (
            'andalucia', 'aragon', 'asturias', 'baleares', 'canarias',
            'cantabria', 'castilla_y_leon', 'castilla_la_mancha', 'cataluna',
            'c_valenciana', 'extremadura', 'galicia', 'madrid', 'murcia',
            'navarra', 'pais_vasco', 'la_rioja', 'ceuta', 'melilla'));
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'materia_t') THEN
        CREATE DOMAIN public.materia_t AS VARCHAR(14) CHECK (VALUE IN (
            'civil', 'familia', 'mercantil', 'penal', 'laboral', 'administrativo'));
    END IF;
END $$;

CREATE TABLE IF NOT EXISTS public.clientes (
    id_cliente                   VARCHAR(11)   PRIMARY KEY CHECK (id_cliente ~ '^CLI-[0-9]{7}$'),
    edad                         SMALLINT      NOT NULL CHECK (edad BETWEEN 18 AND 100),
    ccaa                         public.ccaa_t NOT NULL,
    tamano_hogar                 SMALLINT      NOT NULL CHECK (tamano_hogar BETWEEN 1 AND 6),
    situacion_laboral            VARCHAR(12)   NOT NULL CHECK (situacion_laboral IN (
                                     'empleado', 'autonomo', 'desempleado', 'jubilado', 'estudiante')),
    antiguedad_laboral_anios     SMALLINT      NOT NULL CHECK (antiguedad_laboral_anios >= 0),
    ingresos_mensuales_hogar_eur NUMERIC(12,2) NOT NULL CHECK (ingresos_mensuales_hogar_eur >= 0),
    gastos_fijos_mensuales_eur   NUMERIC(12,2) NOT NULL CHECK (gastos_fijos_mensuales_eur >= 0),
    deuda_total_eur              NUMERIC(12,2) NOT NULL CHECK (deuda_total_eur >= 0),
    patrimonio_eur               NUMERIC(14,2)          CHECK (patrimonio_eur >= 0),
    en_fichero_morosidad         BOOLEAN       NOT NULL,
    fecha_alta                   DATE          NOT NULL
);

CREATE TABLE IF NOT EXISTS public.abogados (
    id_abogado          VARCHAR(9)  PRIMARY KEY CHECK (id_abogado ~ '^ABG-[0-9]{5}$'),
    anios_experiencia   SMALLINT    NOT NULL CHECK (anios_experiencia BETWEEN 0 AND 45),
    especialidad        public.materia_t NOT NULL,
    ccaa                public.ccaa_t NOT NULL,
    fecha_alta_despacho DATE        NOT NULL
);

CREATE TABLE IF NOT EXISTS public.encargos (
    id_encargo           VARCHAR(12)   PRIMARY KEY CHECK (id_encargo ~ '^ENC-[0-9]{8}$'),
    id_cliente           VARCHAR(11)   NOT NULL REFERENCES public.clientes (id_cliente),
    id_abogado           VARCHAR(9)    NOT NULL REFERENCES public.abogados (id_abogado),
    fecha_encargo        DATE          NOT NULL,
    tipo_servicio        VARCHAR(8)    NOT NULL CHECK (tipo_servicio IN ('litigio', 'asesoria', 'contrato')),
    materia              public.materia_t NOT NULL,
    cuantia_estimada_eur NUMERIC(14,2)          CHECK (cuantia_estimada_eur >= 0),
    honorarios_eur       NUMERIC(12,2) NOT NULL CHECK (honorarios_eur > 0),
    numero_cuotas        SMALLINT      NOT NULL CHECK (numero_cuotas IN (1, 3, 6, 12)),
    cuota_mensual_eur    NUMERIC(12,2) NOT NULL CHECK (cuota_mensual_eur > 0),
    fecha_fin_pago       DATE          NOT NULL CHECK (fecha_fin_pago > fecha_encargo),
    pago_completado      BOOLEAN,
    CHECK (cuantia_estimada_eur IS NULL OR tipo_servicio = 'litigio')
);

CREATE INDEX IF NOT EXISTS idx_encargos_cliente ON public.encargos (id_cliente, fecha_encargo);
CREATE INDEX IF NOT EXISTS idx_encargos_abogado ON public.encargos (id_abogado);

CREATE TABLE IF NOT EXISTS public.casos (
    id_caso                VARCHAR(12) PRIMARY KEY CHECK (id_caso ~ '^CAS-[0-9]{8}$'),
    id_encargo             VARCHAR(12) NOT NULL UNIQUE REFERENCES public.encargos (id_encargo),
    jurisdiccion           VARCHAR(12) NOT NULL CHECK (jurisdiccion IN ('civil', 'penal', 'social', 'contencioso')),
    tipo_procedimiento     VARCHAR(40) NOT NULL,
    ccaa_juzgado           public.ccaa_t NOT NULL,
    rol_cliente            VARCHAR(10) NOT NULL CHECK (rol_cliente IN ('demandante', 'demandado')),
    instancia              VARCHAR(9)  NOT NULL CHECK (instancia IN ('primera', 'apelacion')),
    numero_pruebas         SMALLINT    NOT NULL CHECK (numero_pruebas >= 0),
    informe_pericial       BOOLEAN     NOT NULL,
    precedentes_favorables SMALLINT    NOT NULL CHECK (precedentes_favorables >= 0),
    valoracion_inicial     SMALLINT    NOT NULL CHECK (valoracion_inicial BETWEEN 1 AND 5),
    intento_acuerdo_previo BOOLEAN     NOT NULL,
    fecha_inicio           DATE        NOT NULL,
    fecha_fin              DATE                 CHECK (fecha_fin >= fecha_inicio),
    estado                 VARCHAR(9)  NOT NULL CHECK (estado IN ('resuelto', 'en_curso')),
    resultado              VARCHAR(7)           CHECK (resultado IN ('ganado', 'perdido', 'acuerdo')),
    CHECK ((estado = 'resuelto') = (fecha_fin IS NOT NULL AND resultado IS NOT NULL))
);

CREATE INDEX IF NOT EXISTS idx_casos_tipo_ccaa ON public.casos (tipo_procedimiento, ccaa_juzgado, fecha_inicio);
