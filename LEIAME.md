# Trilha (IMD0401, Grupo 3)

Consulta sobre a oferta e o desempenho nos componentes curriculares da **Escola
de Ciências e Tecnologia** e do **Instituto Metrópole Digital**, construída
sobre os dados públicos do Portal de Dados Abertos (https://dados.ufrn.br).

Nenhum CSV acompanha este pacote e nenhum dado é fabricado. A carga obtém tudo
da fonte a cada execução, o que mantém o pacote pequeno e garante que ninguém
trabalhe sobre uma cópia velha.

## Escopo

O sistema não cobre a UFRN inteira. De 23.169 componentes de graduação do
catálogo, entram 996, em três camadas, medidas na carga de 03/12/2026:

| Origem | Quantos | Por que entra |
|---|---|---|
| `NUCLEO` | 639 | unidade responsável é a ECT ou o IMD |
| `EQUIVALENTE` | 127 | de outra unidade, declarado equivalente a um do núcleo |
| `PRE_REQUISITO` | 230 | de outra unidade, alcançável pela cadeia de pré-requisitos a partir do núcleo ou de um equivalente |

O efeito no tamanho da base é grande: `cursa` caiu de 2.194.816 para 421.238
linhas e `turma` de 85.638 para 7.686, e a carga da janela inteira passou de
cerca de vinte minutos para cinco.

O recorte é aplicado na carga, não na leitura: o que não entra não existe para
o resto do sistema. A regra mora em `dominio.py`, porque carga e API precisam
da mesma definição.

As duas camadas de fora do núcleo existem pelo aluno, não por completude. O
equivalente responde "por qual matéria posso trocar esta", e por isso é um
salto só. O pré-requisito é fecho transitivo, porque a cadeia só serve inteira:
parar no primeiro salto deixava a trilha do BTI terminando no ar no meio do
DIMAp. A tela marca cada matéria com a sua origem.

A tabela `curso` continua com a UFRN inteira, de propósito: F07 agrupa o
desempenho pelo curso de origem do aluno, e quem cursa uma matéria do IMD vem
de muitos cursos.

## Requisitos

- Docker Desktop
- Python 3.12 ou mais novo

## 1. Subir o banco

    docker compose up -d

Os scripts de `db/` rodam em ordem na primeira subida e criam o esquema, os
índices, os dois papéis, a tabela de rejeição e o escopo. Para recriar do zero:
`docker compose down -v` e subir de novo.

Os scripts rodam **uma vez só**, com o volume vazio. Se o banco já existia
antes de `db/06_escopo.sql`, o volume precisa ser recriado:

    docker compose down -v && docker compose up -d

Depois disso a carga tem de rodar de novo, porque o escopo é aplicado na carga
e a base antiga tem a UFRN inteira.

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
| `--pular-base` | não recarrega curso, componente, pré-requisito, equivalência e currículo |
| `--somente-base` | carrega só as tabelas que não são por período |
| `--podar` | apaga componente que não abriu turma na janela |

A poda está **desligada por padrão** e só roda depois da janela inteira: com um
período só ela apagaria componente que abre turma num período ainda não
carregado. Mesmo dentro do escopo ela continua destrutiva, porque apaga
justamente o que F06 procura, que é o componente do currículo sem oferta. A
tela resolve melhor o mesmo problema: em vez de sumir com a matéria, ela diz
que a matéria nunca abriu turma na janela.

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

Para pôr no ar de verdade há um terceiro caminho, de um contêiner só, descrito
em [render.yaml](render.yaml) e em [deploy/](deploy/): nginx e uvicorn na mesma
imagem, porque em plano gratuito cada serviço publicado é um endereço próprio e
front e API em endereços diferentes quebrariam a mesma origem de que o cookie
de sessão depende.

## Organização

| Pasta | Conteúdo |
|---|---|
| `db/` | esquema, índices, papéis, rejeição e escopo, em scripts numerados |
| `manutencao/` | cópia de segurança, aplicação do esquema em banco gerenciado e montagem dos DSNs dos papéis. Fica fora de `db/` porque `db/` é montado em `/docker-entrypoint-initdb.d` e o Postgres executa todo `.sh` de lá na primeira subida |
| `deploy/` | imagem única de implantação: nginx servindo o front e passando `/api` ao uvicorn no mesmo contêiner |
| `etl/` | rotina de carga, a única coisa autorizada a escrever nas tabelas do portal |
| `api/` | serviço FastAPI. Único lugar com credencial de banco e chave de modelo |
| `web/` | front React + Vite + TypeScript, com o cliente gerado do OpenAPI |
| `app/` | telas Streamlit, que falam só com a API. Protótipo de referência |
| `dominio.py` | R6, R7, R13 e R14. Fica na raiz porque carga e API usam as mesmas listas |
| `render.yaml` | a implantação descrita num arquivo, para que recriar seja ler e não repetir cliques |
| `.github/workflows/` | a carga agendada, que no ar não tem cron próprio |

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
| `GET /componentes/{codigo}/diagnostico` | por que a matéria aparece sem número |
| `GET /componentes/{codigo}/equivalentes` | por qual matéria dá para trocar |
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
| `GET /cobertura` | o que a base tem período a período, e o que falta |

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
| `TRILHA_COOKIE_SEGURO` | api | exige HTTPS no cookie de sessão | desligado, porque desenvolvimento é `http://localhost` |
| `TRILHA_DSN_ADMIN` | implantação | banco do provedor, para aplicar o esquema e montar os dois DSNs | nenhum |
| `TRILHA_SENHA_READONLY`, `TRILHA_SENHA_APP` | db, implantação | senha de cada papel | senha de desenvolvimento, com aviso |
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

## Turmas que realmente existem

O conjunto Turmas publica quatro situações. Medidas na base da UFRN inteira em
03/12/2026:

| Situação | Turmas | Entra na base |
|---|---|---|
| `CONSOLIDADA` | 79.382 | sim |
| `EXCLUÍDA` | 5.984 | **não** |
| `INTERROMPIDA` | 179 | sim |
| `ABERTA` | 93 | sim |

Turma `EXCLUÍDA` foi desfeita e não aconteceu, mas continuava carregando
27.801 matrículas, das quais 4.889 com situação de encerramento, somando 366
reprovações a indicadores de turmas que não existiram. O filtro é aplicado na
carga, então essas linhas não chegam ao banco.

`INTERROMPIDA` e `ABERTA` ficam: interrompida aconteceu e parou no meio,
aberta está em curso, e o desfecho que elas produzem é desfecho de verdade.

Duas situações de matrícula também estavam fora de todos os grupos de R7, e
por isso sumiam da conta sem deixar rastro: `DISPENSADO` (153) e `AGUARDANDO
DEFERIMENTO` (52). As duas entraram em `NAO_EFETIVADA`. Dispensado não é
aprovação: o aluno foi dispensado por aproveitamento e não cursou, então
contá-lo como aprovado inflaria a taxa com quem nunca sentou na cadeira.

## Por que uma matéria aparece sem número

Era o buraco mais visível do sistema: matéria sem turma, matéria com turma
cancelada e matéria com oito matrículas mostravam o mesmo vazio, e o vazio
parecia defeito. As situações são diferentes e pedem respostas diferentes do
aluno, então cada uma tem a sua frase, servida por
`GET /componentes/{codigo}/diagnostico`.

Medido na base da UFRN inteira em 03/12/2026, antes do recorte: de 23.169
componentes, **59,1% nunca abriram turma** na janela e 8,5% tinham menos de 30
matrículas encerradas. Só 31,7% chegavam a um número apresentável, e é essa a
explicação de a busca parecer vazia com tanta frequência. Dentro do escopo da
ECT e do IMD a proporção melhora: 41,5% completos contra 49,6% sem turma.

A ordem das perguntas é a ordem causal, e vale a primeira que falha:

| Motivo | O que aconteceu |
|---|---|
| `SEM_TURMA` | não abriu turma alguma na janela. Consta do catálogo, pode estar no currículo, não foi ofertada |
| `TURMA_SEM_MATRICULA` | abriu turma, nenhuma matrícula publicada. Costuma ser turma cancelada antes do início |
| `SEM_DESFECHO` | há matrícula, nenhuma com situação final: indeferida, cancelada ou em andamento |
| `AMOSTRA_INSUFICIENTE` | menos de 30 matrículas encerradas. Os absolutos valem, a porcentagem não |
| `COMPLETO` | há número, e a tela ignora este bloco |

A mesma rota devolve a contagem por situação publicada, que é a prestação de
contas da taxa: quem desconfia do número confere de quais situações ele saiu e
quais ficaram de fora. Situação que não está em nenhuma lista de R7 aparece
marcada, porque nenhum indicador a conta e o silêncio não pode passar por
exatidão.

### Código aposentado

Metade do "sem número" tem uma causa só, e ela não é falha da carga: o catálogo
da UFRN guarda o código antigo ao lado do vigente, com o mesmo nome. "Mecânica
dos sólidos" é `ECT1402`, `ECT2412` e `ECT3412`, e só o último ainda abre
turma. Dos 996 componentes do escopo, 512 nunca abriram turma na janela:

| Situação | Quantos | O que é |
|---|---|---|
| Nunca ofertou **e** fora de todo currículo | 337 | código aposentado. Destes, 198 ainda são pré-requisito de alguma matéria viva e 154 têm equivalente que é ofertado |
| Nunca ofertou **mas** está em algum currículo | 175 | não é lixo: é exatamente o que a F06 procura, matéria que o currículo exige e ninguém oferta |

Apagar os 337 na carga seria o caminho curto e está errado: eles sustentam 198
cadeias de pré-requisito e 154 equivalências reais. Então eles continuam no
banco e saem da **tela**, nos três lugares onde o aluno está decidindo o que
cursar:

| Tela | O que acontece |
|---|---|
| Busca | ordenada pela oferta mais recente, e as sem oferta saem da lista. Continuam achavéis pelo código: quem digita `ECT1402` tem o código na mão, tirado do próprio histórico |
| Equivalentes | as sem oferta saem; se *todas* forem sem oferta, aparecem, porque um cartão vazio seria pior |
| Trilha de pré-requisitos | os nós saem e **as setas são religadas por cima deles**: se A exige B e B exige C, com B oculto fica A exige C. Em `DIM0040` o desenho cai de 46 nós para 18 sem perder nenhum caminho |

Em todas, um botão traz de volta, e a contagem do que foi escondido fica à
vista. A tela de matérias sem oferta da coordenação não filtra nada: lá a
ausência de oferta é a resposta, não o ruído.

A lacuna da janela aparece na lateral, vinda de `GET /cobertura`. Hoje falta
2024.1, e um gráfico que pula de 2023.2 para 2024.2 sem dizer nada parece
defeito do sistema quando é defeito da fonte.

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
