-- Escopo do sistema e equivalencia entre componentes.
--
-- O Trilha cobre a Escola de Ciencias e Tecnologia e o Instituto Metropole
-- Digital, e nao a UFRN inteira. O recorte nao e so um filtro de leitura: a
-- carga grava apenas o que esta no escopo, e e isso que torna cada numero
-- conferivel. Com o catalogo inteiro, 41.452 dos 46.426 componentes nunca
-- tinham turma e a busca oferecia materia que a base nao sabia nada sobre.
--
-- Por que a coluna e nao uma tabela de escopo: origem e atributo do
-- componente, um valor por linha, e uma tabela a parte so acrescentaria uma
-- juncao a toda consulta sem acrescentar informacao.

ALTER TABLE componente
    ADD COLUMN origem_escopo TEXT NOT NULL DEFAULT 'NUCLEO'
        CHECK (origem_escopo IN ('NUCLEO', 'EQUIVALENTE', 'PRE_REQUISITO'));

COMMENT ON COLUMN componente.origem_escopo IS
    'NUCLEO: unidade responsavel e a ECT ou o IMD. '
    'EQUIVALENTE: de outra unidade, citado como equivalente de um do nucleo. '
    'PRE_REQUISITO: de outra unidade, exigido por um do nucleo.';

-- A busca e as listagens ordenam e filtram por origem.
CREATE INDEX idx_componente_origem ON componente (origem_escopo);

-- Equivalencia entre componentes (R11 vale para pre-requisito; esta e a outra
-- relacao recursiva que a fonte publica, na coluna equivalencia do catalogo).
--
-- O par e gravado nos dois sentidos pela carga. A fonte declara a equivalencia
-- em uma das pontas apenas, e sem o espelho a tela mostraria a troca quando o
-- aluno chega por IMD0030 e nao quando chega por DIM0320, sendo a mesma troca.
CREATE TABLE equivalencia (
    codigo_componente  TEXT NOT NULL REFERENCES componente(codigo),
    codigo_equivalente TEXT NOT NULL REFERENCES componente(codigo),
    PRIMARY KEY (codigo_componente, codigo_equivalente),
    CHECK (codigo_componente <> codigo_equivalente)
);

COMMENT ON TABLE equivalencia IS
    'Par de componentes que a fonte declara intercambiaveis. Gravado nos dois '
    'sentidos. A leitura e conservadora: a fonte publica uma expressao em '
    'texto e a extracao perde a diferenca entre E e OU, igual a pre_requisito.';

-- O sentido inverso nao e coberto pela chave primaria.
CREATE INDEX idx_equivalencia_inverso
    ON equivalencia (codigo_equivalente, codigo_componente);

-- Dado publico: entra na lista branca de leitura, como pre_requisito.
GRANT SELECT ON equivalencia TO trilha_readonly;

-- A carga grava esta tabela. O GRANT de 03_roles.sql usa ALL TABLES IN SCHEMA,
-- que vale para as tabelas existentes no momento em que ele roda e nao para as
-- criadas depois: sem esta linha a carga morre com permission denied.
GRANT SELECT, INSERT, UPDATE, DELETE ON equivalencia TO trilha_app;
