# Trilha (IMD0401, Grupo 3)

Consulta sobre a oferta e o desempenho nos componentes curriculares da UFRN,
construída sobre os dados públicos do Portal de Dados Abertos
(https://dados.ufrn.br).

Nenhum CSV acompanha este pacote e nenhum dado é fabricado. A carga obtém tudo
da fonte a cada execução, o que mantém o pacote pequeno e garante que ninguém
trabalhe sobre uma cópia velha.

## Requisitos

- Docker Desktop
- Python 3.12 ou mais novo

## 1. Subir o banco

    docker compose up -d

Os scripts de `db/` rodam em ordem na primeira subida e criam o esquema, os
índices, os dois papéis e a tabela de rejeição. Para recriar do zero:
`docker compose down -v` e subir de novo.

## 2. Preparar o Python

    python -m venv .venv
    .\.venv\Scripts\Activate.ps1      # Windows
    pip install -r etl\requirements.txt
    pip install -r api\requirements.txt
    pip install -r app\requirements.txt

## 3. Carregar os dados públicos

Janela inteira, que é o padrão. São 16 períodos, de 2019.1 a 2025.2, e leva
cerca de 20 minutos na primeira vez:

    python etl\carregar.py

Para desenvolver sem esperar a janela toda, carregue um período:

    python etl\carregar.py --periodos 2025.2

Carregar menos períodos carrega menos dados reais, nunca dados de exemplo.

Opções:

| Opção | Efeito |
|---|---|
| `--periodos 2024.2,2025.1` | só os períodos listados |
| `--pular-base` | não recarrega curso, componente, pré-requisito e currículo |
| `--sem-poda` | mantém componente que não abriu turma na janela |

A poda só roda depois da janela inteira. Com um período só ela apagaria
componente que abre turma num período ainda não carregado.

## 4. Subir a API

    $env:TRILHA_SEGREDO_SESSAO = "algo_longo_e_aleatorio"
    uvicorn api.main:app --port 8000

Documentação interativa em http://localhost:8000/docs e contrato em
http://localhost:8000/openapi.json.

Opcional, para a pergunta em português usar a IA:

    $env:TRILHA_LLM_API_KEY = "sua_chave"

Sem a chave, a tela de perguntas roda em modo manual: você escreve o SQL e o
pipeline segue por todos os outros passos, incluindo o validador.

## 5. Rodar o front

Com a API já no ar, em outro terminal:

    cd web
    npm install
    npm run dev

Abre em http://localhost:5173. O Vite serve `/api` por proxy, então o navegador
vê a API na mesma origem e o cookie de sessão funciona sem depender de CORS.

Depois de mudar o contrato da API, com ela no ar, regenere os tipos do cliente:

    npm run tipos

### Protótipo em Streamlit

Continua funcionando e fala com a mesma API, como referência:

    streamlit run app\main.py

## Rodar como vai para o ar

O desenvolvimento acima usa três processos soltos. Para subir a pilha inteira
em contêiner, com o front servindo a API na mesma origem:

    cp .env.exemplo .env          # e preencha
    docker compose -f docker-compose.prod.yml up -d --build
    docker compose -f docker-compose.prod.yml run --rm carga

Abre em http://localhost:8080. Banco e API não publicam porta: ficam na rede
interna. Os detalhes estão em [IMPLANTACAO.md](IMPLANTACAO.md), incluindo o que
falta antes de expor na internet.

## Organização

| Pasta | Conteúdo |
|---|---|
| `db/` | esquema, índices, papéis e tabela de rejeição, em scripts numerados |
| `etl/` | rotina de carga, a única coisa autorizada a escrever nas tabelas do portal |
| `api/` | serviço FastAPI. Único lugar com credencial de banco e chave de modelo |
| `web/` | front React + Vite + TypeScript, com o cliente gerado do OpenAPI |
| `app/` | telas Streamlit, que falam só com a API. Protótipo de referência |
| `dominio.py` | R6, R7, R13 e R14. Fica na raiz porque carga e API usam as mesmas listas |

O navegador nunca fala com o banco. Nenhuma consulta SQL mora em `app/`: toda
leitura passa pela API, igual ao front React que vem depois.

Mudança de esquema entra como novo script numerado em `db/`, aplicado em ordem,
nunca por edição de um script já aplicado.

## O contrato da API

Tudo sob `/api/v1`, JSON, erro no formato `{"erro": "mensagem"}`, teto de 100
linhas em toda listagem.

| Rota | Função |
|---|---|
| `GET /componentes?q=&limite=` | F01 busca |
| `GET /componentes/{codigo}` | detalhe |
| `GET /componentes/{codigo}/aprovacao?por_periodo=&periodos=` | F02 taxa |
| `GET /componentes/{codigo}/trilha?sentido=&profundidade=` | F04 trilha |
| `GET /componentes/{codigo}/preparo` | F14 risco e preparo, com o sinal condicional |
| `GET /componentes/{codigo}/perfil` | F07 desempenho por curso |
| `GET /componentes/{codigo}/turmas?ano=&periodo=` | F05 concorrência |
| `GET /cursos` | lista para os seletores |
| `GET /cursos/{id}/gargalos?semestre=&periodos=&limite=` | F03 gargalos |
| `GET /cursos/{id}/semestres?periodos=` | onde o currículo trava, por semestre |
| `GET /cursos/{id}/sem-oferta?ano=&periodo=` | F06 sem oferta |
| `POST /perguntas` | F10 pergunta em português |
| `PATCH /perguntas/{id}/avaliacao` | F11 avaliação |
| `GET /perguntas?limite=` | F08 histórico da sessão |
| `GET /perguntas/mais-citados?limite=` | F09 mais citados |
| `GET /saude` | estado da API, do banco e da janela carregada |

`GET /componentes/{codigo}/trilha` devolve a origem de cada passo, que é a
aresta do grafo, e a retenção de cada nó. Sem a origem a resposta seria uma
lista com um número de nível, e não daria para desenhar a cadeia.

O autor nunca chega pelo corpo nem pela query. Ele vem de um identificador de
sessão assinado no servidor, em cookie, porque bastaria trocar o valor para ler
o histórico de outra pessoa ou avaliar a consulta dela.

`POST /perguntas` devolve 200 mesmo quando o status não é `OK`: a consulta foi
registrada com sucesso, o que falhou foi a execução, e a tela precisa do
`id_consulta` para permitir a avaliação justamente nesses casos.

## Papéis do banco

- `trilha_readonly`: SELECT apenas nas oito tabelas de dados públicos, com
  tempo máximo de 5 segundos por comando. Roda as telas e o SQL gerado pela IA.
- `trilha_app`: escreve o histórico de consultas e roda a carga.

A separação é parte do desenho, não detalhe de instalação. Mesmo que o
validador de SQL falhe, o banco recusa escrita vinda da tela de perguntas.

## Variáveis de ambiente

| Variável | Onde | Para que serve | Padrão |
|---|---|---|---|
| `TRILHA_DSN` | etl | conexão da carga | `trilha_app` em localhost |
| `TRILHA_DSN_RO` | api | conexão de leitura | `trilha_readonly` |
| `TRILHA_DSN_APP` | api | conexão de escrita do histórico | `trilha_app` |
| `TRILHA_SEGREDO_SESSAO` | api | assina o identificador de sessão | aleatório, com aviso |
| `TRILHA_ORIGENS_CORS` | api | origens do front, separadas por vírgula | `localhost:5173,localhost:8501` |
| `TRILHA_LLM_API_KEY` | api | chave do modelo de linguagem | sem chave, modo manual |
| `TRILHA_LLM_BASE_URL` | api | endereço da API do modelo | `https://api.openai.com/v1` |
| `TRILHA_LLM_MODEL` | api | nome do modelo | `gpt-4o-mini` |
| `TRILHA_API` | app | endereço da API | `http://localhost:8000/api/v1` |
| `VITE_API_URL` | web | endereço da API em produção | vazio, usa a mesma origem |

Sem `TRILHA_SEGREDO_SESSAO` o serviço sobe com segredo aleatório e toda sessão
cai no reinício, o que serve para desenvolver e não para produção. Nenhuma
dessas variáveis entra no repositório.

## Painel da carga

Duas consultas dizem se a carga está bem:

    SELECT * FROM carga ORDER BY ano, periodo;
    SELECT conjunto, motivo, count(*) FROM rejeicao GROUP BY 1, 2 ORDER BY 3 DESC;

Rejeição é linha que a carga não conseguiu gravar, entre 0,5 e 1 por cento do
total. Um salto nesse número é o sinal de que a fonte mudou de formato.

## Limites conhecidos

- O conjunto Turmas é publicado até 2025.2, então a janela para ali. Matrícula
  sem turma não resolve a chave de quatro colunas e seria descartada.
- O recurso rotulado "Turmas de 2024.1" contém os dados de 2024.2, conferido em
  03/12/2026. O período 2024.1 não carrega, e a carga avisa a cada execução em
  vez de gravar o período errado. A janela útil tem 15 períodos.
- O código do componente só é único dentro de um nível de ensino. No catálogo
  completo, 1.793 códigos aparecem com mais de um componente, porque o mesmo
  código é reusado entre graduação, técnico e lato sensu. A carga restringe a
  graduação, onde os 23.169 códigos são únicos.
- O conectivo do pré-requisito se perde. A fonte publica a expressão como
  texto, e a extração grava um par por código citado, o que apaga a diferença
  entre E e OU. A leitura é conservadora de propósito.
- O discente é um rascunho tirado das próprias matrículas, com código
  pseudonimizado e curso. O conjunto Discentes não completa isso: ele
  identifica por matrícula, as matrículas identificam por código
  pseudonimizado, e não há chave de junção entre os dois.
- O portal publica 473 estruturas curriculares contra 1.760 referenciadas em
  Currículo Componente, de modo que só parte dos cursos fica com currículo.
- O portal serve a cadeia de certificados incompleta. A carga monta o pacote
  somando `certifi` ao intermediário da RNP guardado em `etl/certificados/`,
  que expira em novembro de 2030. A verificação fica ligada.
- Os números são um retrato. Cada carga substitui o período inteiro, então um
  número citado em relatório precisa vir com a data da carga.
