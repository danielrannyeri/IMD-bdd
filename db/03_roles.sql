-- Dois papeis, separados por quem escreve o que (premissa 1.3, R12).

-- Somente leitura: executa o SQL gerado pela IA e as consultas do site.
CREATE ROLE trilha_readonly LOGIN PASSWORD 'readonly';
ALTER ROLE trilha_readonly SET statement_timeout = '5s';
GRANT CONNECT ON DATABASE trilha TO trilha_readonly;
GRANT USAGE ON SCHEMA public TO trilha_readonly;

-- So os dados publicos entram na lista branca da IA (nada de consulta/referencia/carga).
GRANT SELECT ON
    curso, componente, turma, turma_horario,
    discente, curriculo, pre_requisito, cursa
TO trilha_readonly;

-- Aplicacao e carga: grava o historico e mantem os dados (ETL apaga e regrava periodo).
CREATE ROLE trilha_app LOGIN PASSWORD 'app';
GRANT CONNECT ON DATABASE trilha TO trilha_app;
GRANT USAGE ON SCHEMA public TO trilha_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO trilha_app;