"""
api/esquemas.py
Formato das respostas.

Existe por dois motivos concretos. Primeiro, o OpenAPI que o FastAPI gera a
partir destes modelos vira o cliente TypeScript do front, em vez de alguem
escrever camada HTTP a mao. Segundo, campo tipado e campo que nao desaparece
sem avisar: amostra_insuficiente nao pode sumir da resposta, porque e ele que
impede um numero vindo de oito matriculas de aparecer igual a um numero vindo
de dezenas de milhares.
"""

from typing import Any, Literal

from pydantic import BaseModel, Field


class Erro(BaseModel):
    erro: str


class Janela(BaseModel):
    de: str = Field(examples=["2019.1"])
    ate: str = Field(examples=["2025.2"])


class Componente(BaseModel):
    codigo: str
    nome: str
    unidade_responsavel: str | None = None


class ComponenteDetalhe(Componente):
    carga_horaria: int | None = None
    tipo: str | None = None


class Aprovacao(BaseModel):
    """Resposta de F02. taxa e atributo derivado, nunca coluna."""
    codigo: str
    aprovados: int
    encerradas: int
    taxa_aprovacao: float | None
    taxa_retencao: float | None
    amostra_insuficiente: bool
    periodos: int
    janela: Janela | None = None


class AprovacaoPeriodo(BaseModel):
    ano: int
    periodo: int
    aprovados: int
    encerradas: int
    taxa_aprovacao: float | None
    taxa_retencao: float | None
    amostra_insuficiente: bool


class AprovacaoSerie(BaseModel):
    codigo: str
    periodos: int
    janela: Janela | None = None
    series: list[AprovacaoPeriodo]


class ItemTrilha(BaseModel):
    nivel: int
    codigo: str
    nome: str
    origem: str | None = Field(
        default=None,
        description="componente de onde este passo veio; e a aresta do grafo")
    retidos: int = 0
    encerradas: int = 0
    taxa_retencao: float | None = None
    amostra_insuficiente: bool = True


class Trilha(BaseModel):
    codigo: str
    sentido: Literal["EXIGE", "DESTRAVA"]
    profundidade: int
    nota: str
    itens: list[ItemTrilha]


class SinalCondicional(BaseModel):
    """O sinal forte do alerta de preparo.

    A retencao propria do pre-requisito diz que ele reprova muito, o que e
    sinal fraco de causa. Isto aqui compara, na mesma escala de nota, como
    chegaram ao alvo os que depois ficaram retidos e os que depois passaram.

    leitura tem tres valores, e um deles e "nao_antecipa": o pre-requisito pode
    simplesmente nao prever nada, e dizer isso e mais util do que insinuar
    causa onde nao ha.
    """
    leitura: Literal["antecipa", "nao_antecipa", "amostra_insuficiente"]
    diferenca: float | None = Field(
        default=None,
        description="media de quem passou no alvo menos a de quem ficou retido")
    n_retidos: int
    media_retidos: float | None
    n_aprovados: int
    media_aprovados: float | None
    retidos_sem_nota_no_pre: int = Field(
        description="retidos no alvo sem nota registrada no pre-requisito antes "
                    "de encara-lo: nao cursaram, ou cursaram sem nota final")


class PreRequisitoRetencao(BaseModel):
    codigo: str
    nome: str
    retidos: int
    encerradas: int
    taxa_retencao: float | None
    amostra_insuficiente: bool
    sinal: SinalCondicional | None = None


class Preparo(BaseModel):
    """Resposta de F14."""
    codigo: str
    taxa_retencao: float | None
    encerradas: int
    amostra_insuficiente: bool
    nota: str
    pre_requisitos: list[PreRequisitoRetencao]


class PerfilCurso(BaseModel):
    curso: str
    aprovados: int
    encerradas: int
    taxa_aprovacao: float | None
    amostra_insuficiente: bool


class Perfil(BaseModel):
    codigo: str
    nota: str
    cursos: list[PerfilCurso]


class Turma(BaseModel):
    """Resposta de F05. Ocupacao, nao desempenho."""
    codigo_turma: str
    capacidade: int | None
    situacao: str | None
    matriculados: int
    por_vaga: float | None
    horarios: str | None


class Curso(BaseModel):
    id_curso: int
    nome: str


class Gargalo(BaseModel):
    codigo: str
    nome: str
    semestre_sugerido: int | None
    obrigatoriedade: bool | None
    retidos: int
    encerradas: int
    taxa_retencao: float | None
    amostra_insuficiente: bool


class SemestreCurriculo(BaseModel):
    """Retencao agregada por semestre sugerido. Diz quando o curso trava, nao
    qual materia trava."""
    semestre: int
    componentes: int
    retidos: int
    encerradas: int
    taxa_retencao: float | None
    amostra_insuficiente: bool


class SemOferta(BaseModel):
    codigo: str
    nome: str
    semestre_sugerido: int | None


class PerguntaEntrada(BaseModel):
    pergunta: str = Field(min_length=10, max_length=500)
    sql: str | None = Field(
        default=None,
        description="Modo manual, para demonstrar o pipeline sem chave de modelo.")


class Resposta(BaseModel):
    """Resposta de F10.

    O HTTP continua 200 quando o status nao e OK, porque a consulta foi
    registrada com sucesso e o que falhou foi a execucao. O front precisa do
    id_consulta para permitir a avaliacao justamente nesses casos.
    """
    id_consulta: int | None = None
    status: Literal["OK", "ERRO_SQL", "ERRO_VALIDACAO", "TEMPO_ESGOTADO", "SEM_SQL"]
    sql_gerado: str | None = None
    colunas: list[str] | None = None
    linhas: list[list[Any]] | None = None
    componentes_citados: list[str] = []
    erro: str | None = None


class AvaliacaoEntrada(BaseModel):
    avaliacao: Literal["UTIL", "INUTIL", "ERRADA"]


class ItemHistorico(BaseModel):
    id_consulta: int
    pergunta: str
    sql_gerado: str | None
    status_execucao: str
    avaliacao: str | None
    data_hora: str


class MaisCitado(BaseModel):
    codigo: str
    nome: str
    citacoes: int
    pct_sem_erro: float | None


class Saude(BaseModel):
    api: str
    banco: dict[str, str]
    janela: Janela | None
    modelo_configurado: bool
