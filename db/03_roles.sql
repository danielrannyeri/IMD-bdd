-- Dois papeis, separados por quem escreve o que (premissa 1.3, R12).
--
-- O script e idempotente e nao fixa o nome do banco. Os dois pontos tem o
-- mesmo motivo: alem do entrypoint do Postgres em contêiner, que roda com o
-- banco 'trilha' e so na primeira subida, este script tambem e aplicado por
-- manutencao/aplicar_esquema.py contra um Postgres gerenciado, onde o nome do
-- banco e escolhido pelo provedor e onde reaplicar precisa ser inofensivo.

-- Somente leitura: executa o SQL gerado pela IA e as consultas do site.
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'trilha_readonly') THEN
        CREATE ROLE trilha_readonly LOGIN PASSWORD 'readonly';
    END IF;
END
$$;

-- Tempo limite de 5s no papel (premissa 1.3): o servidor corta a consulta
-- longa, inclusive a gerada pela IA. Postgres gerenciado pode nao dar
-- CREATEROLE, e sem isso nem o dono do banco altera um papel; nesse caso o
-- aviso sai e o mesmo limite continua valendo, posto pela conexao da API em
-- api/db.py. Duas cercas para a mesma regra, e a de dentro nao depende do
-- provedor.
DO $$
BEGIN
    ALTER ROLE trilha_readonly SET statement_timeout = '5s';
EXCEPTION WHEN insufficient_privilege THEN
    RAISE WARNING 'sem permissao para ALTER ROLE trilha_readonly; o limite de 5s segue pela conexao da API';
END
$$;

DO $$
BEGIN
    EXECUTE format('GRANT CONNECT ON DATABASE %I TO trilha_readonly',
                   current_database());
END
$$;

GRANT USAGE ON SCHEMA public TO trilha_readonly;

-- So os dados publicos entram na lista branca da IA (nada de consulta/referencia/carga).
GRANT SELECT ON
    curso, componente, turma, turma_horario,
    discente, curriculo, pre_requisito, cursa
TO trilha_readonly;

-- Aplicacao e carga: grava o historico e mantem os dados (ETL apaga e regrava periodo).
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'trilha_app') THEN
        CREATE ROLE trilha_app LOGIN PASSWORD 'app';
    END IF;
END
$$;

DO $$
BEGIN
    EXECUTE format('GRANT CONNECT ON DATABASE %I TO trilha_app',
                   current_database());
END
$$;

GRANT USAGE ON SCHEMA public TO trilha_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO trilha_app;
