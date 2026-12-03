"""
dominio.py
Regras de dominio do Trilha. R6, R7, R13 e R14 moram aqui e em lugar nenhum
mais.

Fica na raiz, e nao dentro de etl ou de app, porque carga e consulta precisam
das mesmas listas. Enquanto estavam escritas nos dois lugares, divergir era
questao de tempo, e divergencia aqui muda o numero que o usuario ve.
"""

import re

# R7. Grafia exata observada na base real, acento incluido.
APROVACAO = frozenset({
    "APROVADO",
    "APROVADO POR NOTA",
    "CUMPRIU",
})

RETENCAO = frozenset({
    "REPROVADO",
    "REPROVADO POR MÉDIA E POR FALTAS",
    "REPROVADO POR FALTAS",
    "REPROVADO POR NOTA",
    "REPROVADO POR NOTA E FALTA",
    "TRANCADO",
})

# Denominador da taxa. Como TRANCADO entra aqui, o complemento da aprovacao se
# chama retencao, nunca reprovacao.
ENCERRAMENTO = APROVACAO | RETENCAO

# Matricula que nao chegou a produzir resultado. Carrega, fica fora da conta.
NAO_EFETIVADA = frozenset({
    "INDEFERIDO",
    "CANCELADO",
    "DESISTENCIA",
    "EXCLUIDA",
    "MATRICULADO",
    "EM ESPERA",
})

CLASSIFICADAS = ENCERRAMENTO | NAO_EFETIVADA

# Situacoes que ocupam vaga na turma. Serve a F05, que mede ocupacao e nao
# desempenho, e por isso nao pode usar as listas de R7: MATRICULADO ocupa vaga
# embora nao tenha desfecho, e INDEFERIDO nao ocupa embora conste no arquivo.
# Sem esta distincao o F05 contava solicitacao como matricula e chegava a 83
# matriculados numa turma de capacidade 72.
OCUPA_VAGA = ENCERRAMENTO | {"MATRICULADO"}

# R13. O periodo em andamento entra na oferta e na concorrencia por vaga, que
# sao dados do presente, e fica fora de todo indicador de desempenho, porque o
# arquivo do periodo corrente e republicado ao longo do semestre e a maior
# parte das matriculas ainda nao tem situacao final.
#
# None enquanto a janela carregada nao alcanca periodo aberto, que e o caso
# hoje: o conjunto Turmas para em 2025.2, entao nao ha periodo em andamento
# carregavel. Era um literal 2026.2 espalhado pelo codigo, que nao excluia nada
# e dava a impressao de que a regra estava em vigor.
PERIODO_EM_ANDAMENTO = None

# R14. Piso de matriculas encerradas para exibir porcentagem em vez de apenas
# os numeros absolutos.
MINIMO_AMOSTRA = 30

# Diferenca minima, em pontos de media, para chamar de sinal a distancia entre
# quem passou e quem ficou retido no componente alvo.
#
# E decisao do grupo, nao teste estatistico. Serve so para escolher a frase que
# a tela usa; os dois numeros aparecem sempre, lado a lado, para quem quiser
# julgar por conta propria. Meio ponto numa media de 0 a 10 e a menor distancia
# que o grupo considerou digna de ser apontada a um aluno.
DIFERENCA_MINIMA_SINAL = 0.5

CODIGO_COMPONENTE = re.compile(r"[A-Z]{2,4}\d{3,4}")


def lista(conjunto):
    """psycopg adapta list para array do Postgres, frozenset nao."""
    return sorted(conjunto)


def resumo_aprovacao(aprovados, encerradas):
    """Atributos derivados da taxa, mais a marca de R14.

    Taxa nao e coluna em nenhuma tabela, e calculada a cada leitura, para nao
    existir numero guardado que possa divergir da base. A marca de amostra
    insuficiente vem junto do resultado, e nao em lugar dele: abaixo do piso os
    numeros absolutos continuam validos, so a porcentagem e que e fragil.
    """
    # count() chega como int e sum() como Decimal, porque o Postgres devolve
    # numeric na soma. Converter aqui evita que cada chamador se lembre disso.
    aprovados = int(aprovados or 0)
    encerradas = int(encerradas or 0)
    if encerradas == 0:
        return {
            "aprovados": 0,
            "encerradas": 0,
            "taxa_aprovacao": None,
            "taxa_retencao": None,
            "amostra_insuficiente": True,
        }
    taxa = round(100.0 * aprovados / encerradas, 1)
    return {
        "aprovados": aprovados,
        "encerradas": encerradas,
        "taxa_aprovacao": taxa,
        "taxa_retencao": round(100.0 - taxa, 1),
        "amostra_insuficiente": encerradas < MINIMO_AMOSTRA,
    }


def ler_sinal(n_retidos, media_retidos, n_aprovados, media_aprovados):
    """Classifica o sinal condicional do alerta de preparo.

    A retencao propria do pre-requisito e sinal fraco de causa: diz que ele
    reprova muito, nao que ele explique a reprovacao no alvo. O sinal forte e
    condicional, e compara duas populacoes na mesma escala de nota: entre quem
    ficou retido no alvo e entre quem passou, como cada grupo tinha ido no
    pre-requisito antes.

    Tres desfechos, e um deles e "nao prediz". Medido em DIM0121, a nota em
    IMD0028 sai 6,04 entre os retidos e 5,94 entre os aprovados, diferenca
    negativa: ali o pre-requisito nao antecipa nada, e a tela precisa poder
    dizer isso em vez de insinuar causa onde nao ha.
    """
    if (n_retidos or 0) < MINIMO_AMOSTRA or (n_aprovados or 0) < MINIMO_AMOSTRA:
        return "amostra_insuficiente", None
    diferenca = round(float(media_aprovados) - float(media_retidos), 2)
    if diferenca >= DIFERENCA_MINIMA_SINAL:
        return "antecipa", diferenca
    return "nao_antecipa", diferenca


def filtro_periodo_encerrado(tabela=None):
    """Clausula SQL de R13 para a tabela indicada.

    Os valores vem de PERIODO_EM_ANDAMENTO, constante do modulo, e nunca de
    entrada do usuario, entao interpolar aqui nao abre injecao.
    """
    if PERIODO_EM_ANDAMENTO is None:
        return "TRUE"
    ano, numero = PERIODO_EM_ANDAMENTO
    prefixo = f"{tabela}." if tabela else ""
    return f"NOT ({prefixo}ano = {ano} AND {prefixo}periodo = {numero})"


def numero(texto):
    """Decimal com virgula para float. Vazio vira None."""
    texto = (texto or "").strip()
    if not texto:
        return None
    try:
        return float(texto.replace(",", "."))
    except ValueError:
        return None


def inteiro(texto):
    texto = (texto or "").strip()
    if not texto:
        return None
    try:
        return int(texto)
    except ValueError:
        return None


def obrigatorio(texto):
    """tipo_vinculo_componente para booleano. Prefixo, nao igualdade, para nao
    depender da acentuacao do arquivo."""
    valor = (texto or "").strip().upper()
    if not valor:
        return None
    return valor.startswith("OBRIG")


def pares_pre_requisito(codigo, expressao, existentes):
    """R11 e F13. Extrai os codigos citados na expressao publicada.

    A leitura e conservadora de proposito: a expressao mistura codigos,
    conectivos e parenteses, e a extracao perde a diferenca entre E e OU.
    Errar para mais mantem o componente certo na tela, ao custo de uma cadeia
    mais pesada do que a real.
    """
    for pre in set(CODIGO_COMPONENTE.findall((expressao or "").upper())):
        if pre != codigo and pre in existentes:
            yield codigo, pre


class Matriculas:
    """R6. A fonte publica uma linha por unidade de avaliacao, nao por
    matricula. Em 2025.2 sao 671.330 linhas para 205.664 pares discente-turma.

    Consolida guardando uma linha por par, e entre as unidades vence a de maior
    numero: e o desfecho que de fato aconteceu com o aluno. A regra importa
    porque em 2.348 pares a situacao diverge entre unidades, tipicamente
    INDEFERIDO na unidade 1 virando APROVADO no fim, e tomar a primeira linha
    jogava 1.421 matriculas fora do indicador.
    """

    __slots__ = ("_por_par", "lidas", "sem_chave")

    def __init__(self):
        self._por_par = {}
        self.lidas = 0
        self.sem_chave = 0

    def adicionar(self, discente, id_turma, unidade, media, faltas, situacao, id_curso):
        self.lidas += 1
        if not discente or not id_turma or not situacao:
            self.sem_chave += 1
            return False

        chave = (discente, id_turma)
        anterior = self._por_par.get(chave)
        if anterior is not None and anterior[0] >= unidade:
            return True
        self._por_par[chave] = (unidade, media, faltas, situacao, id_curso)
        return True

    def __len__(self):
        return len(self._por_par)

    def itens(self):
        """Gera (discente, id_turma, media, faltas, situacao, id_curso)."""
        for (discente, id_turma), dados in self._por_par.items():
            _, media, faltas, situacao, id_curso = dados
            yield discente, id_turma, media, faltas, situacao, id_curso

    def situacoes_nao_classificadas(self):
        """Situacoes fora dos dois grupos de R7, com a contagem de cada uma.

        Situacao nova na fonte carrega, mas nenhum indicador a usa ate o grupo
        decidir onde ela entra, e a carga precisa avisar que ela apareceu.
        """
        contagem = {}
        for dados in self._por_par.values():
            situacao = dados[3]
            if situacao not in CLASSIFICADAS:
                contagem[situacao] = contagem.get(situacao, 0) + 1
        return contagem
