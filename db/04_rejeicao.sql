-- Linhas descartadas na carga, com o motivo e o numero da linha no arquivo.
-- A secao 4.7 da Entrega 2 promete esta tabela e o esquema inicial nao a tinha:
-- sem ela a rejeicao existia apenas como contador em carga, o que diz que algo
-- foi descartado mas nao o que, nem onde olhar.
--
-- Serve de painel do ETL. Um salto no volume por motivo e o sinal de que a
-- fonte mudou de formato, que foi o problema mais frequente na implementacao.

CREATE TABLE rejeicao (
    id_rejeicao BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    conjunto    TEXT        NOT NULL,
    ano         INTEGER     NOT NULL,
    periodo     INTEGER     NOT NULL,
    linha       INTEGER,                -- numero da linha no CSV, cabecalho incluido
    motivo      TEXT        NOT NULL,
    detalhe     TEXT,
    data_carga  TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Agrupamento por motivo dentro de um periodo, que e como a tabela e lida.
CREATE INDEX idx_rejeicao_periodo_motivo
    ON rejeicao (conjunto, ano, periodo, motivo);

-- Somente a carga escreve e le. Nao e dado publico, entao trilha_readonly fica
-- de fora: a lista branca da IA continua com as oito tabelas do portal.
GRANT SELECT, INSERT, DELETE ON rejeicao TO trilha_app;
