-- Esquema logico do projeto Trilha (IMD0401, Grupo 3).
-- Derivado do ERD da Entrega 2. Mantido em 3FN, sem tabelas ou colunas extras.

-- Extensoes da busca por nome (F01): trigramas + remocao de acentos.
CREATE EXTENSION IF NOT EXISTS pg_trgm;
CREATE EXTENSION IF NOT EXISTS unaccent;

-- unaccent() nao e IMMUTABLE, entao nao pode ir direto num indice.
-- Este wrapper fixa o dicionario e e IMMUTABLE, padrao recomendado
-- para indexar busca sem acento.
CREATE OR REPLACE FUNCTION f_unaccent(texto text)
RETURNS text
LANGUAGE sql IMMUTABLE PARALLEL SAFE STRICT
AS $$ SELECT public.unaccent('public.unaccent'::regdictionary, texto) $$;
-- Entidades fortes
CREATE TABLE curso (
    id_curso        INTEGER PRIMARY KEY,
    nome            TEXT NOT NULL,
    unidade         TEXT,
    grau_academico  TEXT,
    turno           TEXT
);

CREATE TABLE componente (
    codigo              TEXT PRIMARY KEY,
    nome                TEXT NOT NULL,
    carga_horaria       INTEGER,
    tipo                TEXT,
    unidade_responsavel TEXT
);

-- Entidade fraca: identificada por componente + codigo + ano + periodo (R2, R3).
CREATE TABLE turma (
    codigo_componente TEXT    NOT NULL REFERENCES componente(codigo),
    codigo_turma      TEXT    NOT NULL,
    ano               INTEGER NOT NULL,
    periodo           INTEGER NOT NULL,
    capacidade        INTEGER,
    situacao          TEXT,
    PRIMARY KEY (codigo_componente, codigo_turma, ano, periodo)
);

-- horario multivalorado em tabela propria, para atender a 1FN.
CREATE TABLE turma_horario (
    codigo_componente TEXT    NOT NULL,
    codigo_turma      TEXT    NOT NULL,
    ano               INTEGER NOT NULL,
    periodo           INTEGER NOT NULL,
    horario           TEXT    NOT NULL,
    PRIMARY KEY (codigo_componente, codigo_turma, ano, periodo, horario),
    FOREIGN KEY (codigo_componente, codigo_turma, ano, periodo)
        REFERENCES turma (codigo_componente, codigo_turma, ano, periodo)
);

CREATE TABLE discente (
    id_discente    CHAR(32) PRIMARY KEY,       -- codigo pseudonimizado da fonte
    id_curso       INTEGER  NOT NULL REFERENCES curso(id_curso),  -- R8
    ano_ingresso   INTEGER,
    forma_ingresso TEXT,
    status         TEXT
);

-- Relacionamento curso-componente (R9, R10).
CREATE TABLE curriculo (
    id_curso          INTEGER NOT NULL REFERENCES curso(id_curso),
    codigo_componente TEXT    NOT NULL REFERENCES componente(codigo),
    semestre_sugerido INTEGER,
    obrigatoriedade   BOOLEAN,
    PRIMARY KEY (id_curso, codigo_componente)
);

-- Relacionamento recursivo de pre-requisito (R11).
CREATE TABLE pre_requisito (
    codigo_componente    TEXT NOT NULL REFERENCES componente(codigo),
    codigo_pre_requisito TEXT NOT NULL REFERENCES componente(codigo),
    PRIMARY KEY (codigo_componente, codigo_pre_requisito),
    CHECK (codigo_componente <> codigo_pre_requisito)
);

-- Matricula consolidada: 1 linha por discente-turma (R6, R7).
CREATE TABLE cursa (
    id_discente       CHAR(32) NOT NULL REFERENCES discente(id_discente),
    codigo_componente TEXT     NOT NULL,
    codigo_turma      TEXT     NOT NULL,
    ano               INTEGER  NOT NULL,
    periodo           INTEGER  NOT NULL,
    media_final       NUMERIC,            -- aceita NULL (ex.: trancamento)
    numero_faltas     INTEGER,
    situacao          TEXT,
    PRIMARY KEY (id_discente, codigo_componente, codigo_turma, ano, periodo),
    FOREIGN KEY (codigo_componente, codigo_turma, ano, periodo)
        REFERENCES turma (codigo_componente, codigo_turma, ano, periodo)
);

-- Consulta em linguagem natural e seu desfecho (R12).
CREATE TABLE consulta (
    id_consulta     INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    pergunta        TEXT NOT NULL CHECK (char_length(pergunta) BETWEEN 10 AND 500),
    sql_gerado      TEXT,
    autor           TEXT NOT NULL,
    data_hora       TIMESTAMPTZ NOT NULL DEFAULT now(),
    status_execucao TEXT NOT NULL CHECK (status_execucao IN
        ('EM_EXECUCAO','OK','ERRO_SQL','ERRO_VALIDACAO','TEMPO_ESGOTADO')),
    avaliacao       TEXT CHECK (avaliacao IN ('UTIL','INUTIL','ERRADA'))  -- NULL ate avaliar
);

CREATE TABLE referencia (
    id_consulta       INTEGER NOT NULL REFERENCES consulta(id_consulta),
    codigo_componente TEXT    NOT NULL REFERENCES componente(codigo),
    PRIMARY KEY (id_consulta, codigo_componente)
);

-- Controle do ETL: 1 linha por conjunto-periodo carregado.
CREATE TABLE carga (
    conjunto            TEXT    NOT NULL,
    ano                 INTEGER NOT NULL,
    periodo             INTEGER NOT NULL,
    checksum            TEXT,
    data_download       TIMESTAMPTZ,
    status              TEXT,
    linhas_lidas        INTEGER,
    linhas_consolidadas INTEGER,
    linhas_rejeitadas   INTEGER,
    PRIMARY KEY (conjunto, ano, periodo)
);