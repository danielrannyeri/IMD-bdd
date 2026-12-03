"""
etl/config.py
Configuracao da carga: fonte, janela letiva, conjuntos e colunas.
Regras de dominio nao moram aqui, ficam em dominio.py.
"""

import os

CKAN = "https://dados.ufrn.br"

# Janela letiva carregada, do mais antigo para o mais recente.
# O teto e 2025.2 porque o conjunto Turmas nao e publicado depois disso:
# matricula sem turma nao resolve a chave de quatro colunas e seria rejeitada.
# Inclui os periodos especiais 2020.5 e 2020.6, previstos em R3.
JANELA = (
    (2019, 1), (2019, 2),
    (2020, 1), (2020, 2), (2020, 5), (2020, 6),
    (2021, 1), (2021, 2),
    (2022, 1), (2022, 2),
    (2023, 1), (2023, 2),
    # 2024.1 continua listado de proposito. O portal publica o recurso rotulado
    # "Turmas de 2024.1" com o conteudo de 2024.2, conferido em 03/12/2026, e
    # por isso o periodo nao carrega e a carga avisa a cada execucao. Se o
    # portal corrigir o arquivo, a carga passa a pegar o periodo sem alteracao
    # de codigo. Tirar da lista esconderia a lacuna.
    (2024, 1), (2024, 2),
    (2025, 1), (2025, 2),
)

# R13, o periodo em andamento, mora em dominio.py na raiz, porque a consulta
# precisa da mesma regra que a carga.

# Escopo declarado: pos-graduacao, tecnico e lato sensu ficam fora.
# A comparacao e por prefixo para nao depender da acentuacao do arquivo.
# Vale para nivel_ensino em turmas e em curriculo-componente.
PREFIXO_NIVEL_GRADUACAO = "GRADUA"

# Em componentes-curriculares o nivel vem codificado numa letra, e G e
# graduacao. O filtro e indispensavel, nao e refinamento de escopo: o mesmo
# codigo e reusado entre niveis, e entre os 48.317 registros do catalogo 1.793
# codigos aparecem com mais de um componente. IMD1001, por exemplo, e
# MATEMATICA ELEMENTAR na graduacao e SEMINARIOS DE INTEGRACAO II no tecnico.
# Restringindo a G sobram 23.169 codigos, todos unicos, e R1 volta a valer.
NIVEL_COMPONENTE_GRADUACAO = "G"

# Conjuntos do portal. O segundo elemento filtra os recursos CSV pelo nome.
#
# curriculo nao filtra por nome de proposito: os recursos se chamam
# "Curriculo Componente - Graduacao" e "Curriculo Componente - Pos Graduacao",
# e qualquer filtro por "Gradua" casa com os dois. O escopo e aplicado pela
# coluna nivel_ensino de cada linha, que e o dado e nao o rotulo.
CONJUNTOS = {
    "cursos": ("cursos-ufrn", None),
    "componentes": ("componentes-curriculares", None),
    "estruturas": ("estruturas-curriculares", None),
    "curriculo": ("curriculo-componente", None),
    "turmas": ("turmas", None),
    "matriculas": ("matriculas-componentes", None),
}

# Colunas lidas de cada conjunto. A carga confere estes nomes contra o
# cabecalho real antes de inserir qualquer linha e para com o cabecalho a vista.
COLUNAS = {
    "cursos": ("id_curso", "nome", "unidade_responsavel", "grau_academico", "turno"),
    "componentes": ("id_componente", "codigo", "nome", "ch_total",
                    "tipo_componente", "unidade_responsavel", "pre_requisito",
                    "nivel"),
    "estruturas": ("id_curriculo", "id_curso"),
    "curriculo": ("id_curriculo", "id_componente_curricular",
                  "semestre_oferta", "tipo_vinculo_componente", "nivel_ensino"),
    "turmas": ("id_turma", "codigo_turma", "id_componente_curricular",
               "ano", "periodo", "capacidade_aluno", "situacao_turma",
               "descricao_horario", "nivel_ensino"),
    "matriculas": ("id_turma", "discente", "id_curso", "unidade",
                   "media_final", "numero_total_faltas", "descricao"),
}

DSN = os.environ.get(
    "TRILHA_DSN",
    "host=localhost port=5432 dbname=trilha user=trilha_app password=app",
)

# A verificacao de certificado fica ligada. O portal serve a cadeia incompleta,
# e quem a completa e o pacote montado em portal.py, que soma certifi ao
# intermediario da RNP guardado em etl/certificados. Desligar a verificacao
# nao e alternativa.
TEMPO_LIMITE_API = 60
TEMPO_LIMITE_DOWNLOAD = 900
