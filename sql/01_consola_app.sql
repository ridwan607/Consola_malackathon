-- Estado propio de la consola de analista: usuarios, alertas, notas y auditoría.
-- Requiere que existan los roles consola_app y consola_lectura (ver CONTRATO_DATOS.md).
-- Idempotente: se puede ejecutar varias veces.

CREATE SCHEMA IF NOT EXISTS consola_app AUTHORIZATION consola_app;
REVOKE ALL ON SCHEMA consola_app FROM PUBLIC;

SET ROLE consola_app;

CREATE TABLE IF NOT EXISTS consola_app.usuarios (
    usuario         text PRIMARY KEY CHECK (usuario ~ '^[a-z0-9._-]{3,32}$'),
    rol             text NOT NULL CHECK (rol IN ('analista', 'responsable')),
    hash            text NOT NULL,                        -- bcrypt
    intentos        integer NOT NULL DEFAULT 0,
    bloqueado_hasta timestamptz,
    activo          boolean NOT NULL DEFAULT true,
    creado          timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS consola_app.alertas (
    id          bigserial PRIMARY KEY,
    creada      timestamptz NOT NULL DEFAULT now(),
    actualizada timestamptz NOT NULL DEFAULT now(),
    regla       text NOT NULL,                            -- rule_id o 'manual'
    titulo      text NOT NULL CHECK (length(titulo) <= 300),
    severidad   text NOT NULL CHECK (severidad IN ('low', 'medium', 'high', 'critical')),
    tecnica     text CHECK (tecnica ~ '^T[0-9]{4}(\.[0-9]{3})?$'),
    ts_evento   timestamptz,
    host        text,
    user_name   text,
    src_ip      text,
    detalle     text CHECK (length(detalle) <= 4000),
    event_ids   bigint[] NOT NULL DEFAULT '{}',
    huella      text NOT NULL,                            -- deduplicación de reglas
    estado      text NOT NULL DEFAULT 'nueva'
                CHECK (estado IN ('nueva', 'en_investigacion', 'cerrada')),
    asignada_a  text REFERENCES consola_app.usuarios (usuario),
    UNIQUE (regla, huella)
);
CREATE INDEX IF NOT EXISTS ix_alertas_estado ON consola_app.alertas (estado, creada DESC);

-- Notas de caso: solo se añaden (cadena de custodia), nunca se editan ni borran.
CREATE TABLE IF NOT EXISTS consola_app.notas (
    id        bigserial PRIMARY KEY,
    alerta_id bigint NOT NULL REFERENCES consola_app.alertas (id),
    autor     text NOT NULL REFERENCES consola_app.usuarios (usuario),
    ts        timestamptz NOT NULL DEFAULT now(),
    texto     text NOT NULL CHECK (length(texto) BETWEEN 1 AND 4000)
);
CREATE INDEX IF NOT EXISTS ix_notas_alerta ON consola_app.notas (alerta_id, ts);

CREATE TABLE IF NOT EXISTS consola_app.auditoria (
    id      bigserial PRIMARY KEY,
    ts      timestamptz NOT NULL DEFAULT now(),
    usuario text,
    accion  text NOT NULL,
    objeto  text,
    detalle text
);

RESET ROLE;
