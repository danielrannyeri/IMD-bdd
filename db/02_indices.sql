-- Um indice por consulta principal da Etapa 3. Justificativa no relatorio.

-- F01: busca por nome sem acento e em minusculas, via trigramas.
CREATE INDEX idx_componente_nome_trgm
    ON componente USING gin (f_unaccent(lower(nome)) gin_trgm_ops);

-- F02, F03, F05, F14: filtro e agregacao de matriculas por componente/periodo.
CREATE INDEX idx_cursa_componente_periodo
    ON cursa (codigo_componente, ano, periodo, codigo_turma, situacao);

-- F05, F06: turmas por periodo (oferta e concorrencia).
CREATE INDEX idx_turma_periodo
    ON turma (ano, periodo);

-- F03, F06: varredura do curriculo por semestre sugerido.
CREATE INDEX idx_curriculo_curso_semestre
    ON curriculo (id_curso, semestre_sugerido);

-- F04 sentido DESTRAVA: o sentido direto ja usa a PK.
CREATE INDEX idx_prereq_inverso
    ON pre_requisito (codigo_pre_requisito, codigo_componente);

-- F07: agrupamento de discentes por curso.
CREATE INDEX idx_discente_curso
    ON discente (id_curso);

-- F08: ultimas consultas do autor.
CREATE INDEX idx_consulta_autor_data
    ON consulta (autor, data_hora DESC);