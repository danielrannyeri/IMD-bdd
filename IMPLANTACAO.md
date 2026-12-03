# Implantação do Trilha

Três peças ficam no ar e uma não. A carga sobe, roda e morre: é tarefa
agendada, não serviço perpétuo.

```
navegador ──HTTPS──> front estático (nginx ou CDN)
                          │ /api
                          ▼
                     API FastAPI em contêiner
                          │ duas conexões, uma por papel
                          ▼
                     PostgreSQL 17
                          ▲
                          │ a única coisa que escreve nas tabelas do portal
                     carga, como tarefa agendada
```

O navegador nunca fala com o banco. As credenciais de banco e a chave do
modelo de linguagem existem só no processo da API.

## Subir a pilha inteira

```
cp .env.exemplo .env          # e preencha
docker compose -f docker-compose.prod.yml up -d --build
docker compose -f docker-compose.prod.yml run --rm carga
```

O front fica em http://localhost:8080 e serve `/api` por proxy até a API, de
modo que tudo roda na mesma origem.

Os segredos saem assim:

```
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

## Dois ambientes, dois projetos

`docker-compose.yml` sobe só o banco, para desenvolver com a API e o front
rodando no host. `docker-compose.prod.yml` sobe a pilha inteira e declara
`name: trilha-prod`.

O nome explícito não é enfeite. Sem ele os dois arquivos compartilham o projeto
e o serviço `db`, e subir um **destrói o contêiner do outro**. Os volumes
sobrevivem, mas o contêiner some, o que parece perda de dados até alguém
conferir.

Para semear um ambiente a partir do outro, sem esperar a carga inteira:

    docker exec trilha_db pg_dump -U postgres -d trilha         --data-only --disable-triggers --no-owner         --table=curso --table=componente --table=pre_requisito         --table=curriculo --table=turma --table=turma_horario         --table=discente --table=cursa --table=carga --table=rejeicao       | docker exec -i trilha-prod-db-1 psql -U postgres -d trilha -v ON_ERROR_STOP=1

Isso copia apenas os dados públicos. `consulta` e `referencia` ficam de fora de
propósito: o uso de um ambiente não é o uso do outro.

## As três formas de servir o front

**Mesma origem, que é o padrão deste compose.** O nginx serve os arquivos
estáticos e encaminha `/api` para a API. O cookie de sessão funciona sem
depender de CORS com credencial, e há um lugar só para configurar TLS.

**Front em CDN, com a API em outra origem.** Construa com a URL pública e
liste a origem do front na API:

```
docker compose -f docker-compose.prod.yml build \
  --build-arg VITE_API_URL=https://api.seu-dominio.br web
```

```
TRILHA_ORIGENS_CORS=https://trilha.seu-dominio.br
```

Curinga não é aceito pela API. Ela guarda credencial de banco e chave de
modelo, e `allow_credentials` com curinga deixaria qualquer página usar o
cookie de quem estiver autenticado.

**Tudo num contêiner só**, que é o caminho de plano gratuito. Mesma origem,
mas sem compose: nginx e uvicorn dentro da mesma imagem. Ver *Implantar no
Render* abaixo.

## Onde hospedar

| Peça | Requisito que não é negociável |
|---|---|
| Banco | Postgres gerenciado. Criar papéis próprios é o desejável, não o indispensável: veja a ressalva sobre `CREATEROLE` abaixo |
| API | Qualquer plataforma que rode contêiner |
| Front | Qualquer hospedagem de estático, ou o mesmo contêiner da API |
| Carga | Agendador que rode um contêiner, ou um processo, até o fim |

Os scripts de `db/` rodam uma vez, na criação, pelo entrypoint do Postgres em
contêiner. Postgres gerenciado não tem esse entrypoint: o banco nasce criado e
vazio. Quem aplica o esquema nesse caso é:

```
python manutencao/aplicar_esquema.py "postgresql://usuario:senha@host/banco"
```

Ele aplica os `db/*.sql` na ordem do nome, uma transação por arquivo, e registra
o que aplicou na tabela `migracao`. Reaplicar não faz nada, e é isso que torna
a recriação do banco um comando só — o que importa em provedor cujo banco
gratuito expira. As senhas dos dois papéis saem de `TRILHA_SENHA_READONLY` e
`TRILHA_SENHA_APP`, como faz `db/05_senhas.sh` no contêiner.

### A ressalva do `CREATEROLE`

Postgres gerenciado não dá superusuário. Duas coisas que fazemos dependem de
permissão que o provedor pode não dar, e foram medidas num banco de teste cujo
dono não tinha `CREATEROLE`:

| Operação | Sem `CREATEROLE` | Saída |
|---|---|---|
| `CREATE EXTENSION pg_trgm`, `unaccent` | funciona | são *trusted* desde o Postgres 13: o dono do banco as cria |
| `CREATE ROLE` | falha | o script para antes de começar e diz para criar os dois papéis no painel do provedor |
| `ALTER ROLE ... SET statement_timeout` | falha | sai aviso; o limite de 5 s continua valendo, posto pela própria conexão da API |
| `ALTER ROLE ... PASSWORD` | falha | sai aviso; defina a senha no painel e use a mesma nos DSNs |
| `GRANT` nas tabelas | funciona | quem aplicou o esquema é dono das tabelas |

O tempo limite de 5 s está em dois lugares de propósito: no papel
(`db/03_roles.sql`) e na conexão de leitura da API
([api/db.py](api/db.py), via `TEMPO_LIMITE_LEITURA_MS`). A cerca de dentro não
depende do provedor. Medido no banco de teste: uma consulta de 7 s é cortada
pelo servidor mesmo com o papel sem atributo nenhum.

A separação entre leitura e escrita **não** é abandonada quando falta
`CREATEROLE`: os papéis passam a ser criados no painel do provedor, e o
`GRANT` continua vindo do `db/03_roles.sql`. O que se perde é só a automação.

## Implantar no Render, num contêiner só

[render.yaml](render.yaml) descreve a implantação inteira: um serviço web
a partir de [deploy/Dockerfile](deploy/Dockerfile) e um Postgres gratuito.
No painel do Render: **New → Blueprint**, apontando para este repositório.

### Por que um contêiner só

Em desenvolvimento e no `docker-compose.prod.yml` são três peças (`db`, `api`,
`web`). Em plano gratuito, cada serviço publicado ganha um endereço próprio, e
front e API em endereços diferentes quebrariam a mesma origem de que o cookie
de sessão depende — ele é `httponly`, `samesite=lax` e agora também `secure`.
Então a imagem de implantação junta os dois: nginx serve o front estático e
entrega `/api` ao uvicorn em `127.0.0.1`, dentro do mesmo contêiner.

Dois processos numa imagem é exceção, e tem rede de segurança: se qualquer um
dos dois morrer, [deploy/entrada.sh](deploy/entrada.sh) derruba o contêiner
inteiro. Sem isso o uvicorn poderia morrer calado e o nginx seguiria servindo o
front com toda chamada de API em 502 — a pior falha possível, porque parece no
ar e não está.

### O que a partida do contêiner faz

1. Aplica o esquema, se `TRILHA_DSN_ADMIN` estiver definida
   (`TRILHA_APLICAR_ESQUEMA=0` desliga). Aplicar é inofensivo, e assim não
   existe passo manual esquecido entre criar o banco e o ar.
2. Monta `TRILHA_DSN_RO` e `TRILHA_DSN_APP` a partir de `TRILHA_DSN_ADMIN`,
   trocando usuário e senha pelos dos dois papéis
   ([manutencao/dsn_papel.py](manutencao/dsn_papel.py)). O provedor entrega uma
   connection string só, e o `render.yaml` não junta texto; a API não consulta
   com o usuário do provedor.
3. Substitui a porta no `nginx.conf`, confere o arquivo, e sobe os dois
   processos.

### Variáveis

| Variável | De onde vem |
|---|---|
| `TRILHA_DSN_ADMIN` | do próprio banco, pelo `fromDatabase` do blueprint |
| `TRILHA_SENHA_READONLY`, `TRILHA_SENHA_APP` | geradas uma vez pelo Render. O mesmo valor vai para o `ALTER ROLE` e para o DSN, então os dois lados não saem de sincronia |
| `TRILHA_SEGREDO_SESSAO` | gerada uma vez. Se mudar, toda sessão cai |
| `TRILHA_COOKIE_SEGURO` | `1` no ar. Fica desligado em desenvolvimento, senão o navegador nunca devolveria o cookie em `http://localhost` |
| `TRILHA_ORIGENS_CORS` | vazia. Front e API saem do mesmo endereço, e CORS só existe para outra origem |
| `TRILHA_LLM_API_KEY` | digitada no painel (`sync: false`), nunca no repositório |

### O banco gratuito expira em 30 dias

É o preço do plano. Recriar é rotina, não acidente, e por isso o esquema é
aplicado por script:

1. Crie o novo Postgres (ou deixe o blueprint criar).
2. Aponte `TRILHA_DSN_ADMIN` do serviço web para ele.
3. Reimplante. A partida aplica os `db/*.sql` no banco vazio.
4. Rode a carga (abaixo). São 996 componentes, 7.686 turmas e 421.238
   matrículas, cerca de 5 minutos, 112 MB — cabe no 1 GB do plano.
5. `consulta` e `referencia` não voltam da fonte. Restaure da cópia de
   segurança se quiser preservar o histórico de uso.

### O que o plano gratuito custa

| Limite | Efeito |
|---|---|
| O serviço web hiberna sem acesso | a primeira visita depois da pausa espera a imagem subir |
| Banco expira em 30 dias | o procedimento acima |
| Sem cron job | a carga é agendada no GitHub Actions |

## Periodicidade da carga

| Conjunto | Quando | Por quê |
|---|---|---|
| Turmas e Matrículas | semanal no período corrente, uma vez após encerrar | a carga semanal alimenta oferta e concorrência; desempenho só depois do encerramento, por R13 |
| Componentes Curriculares | uma vez por período letivo | dispara a regravação dos pré-requisitos |
| Currículo e Estruturas | anual, conferindo a cada período | o currículo não é versionado, a carga substitui o vínculo vigente |
| Cursos | trimestral | tabela pequena e quase estável |

Exemplo de agendamento em máquina própria, semanal às segundas de madrugada:

```
0 3 * * 1  cd /opt/trilha && docker compose -f docker-compose.prod.yml run --rm carga --periodos 2025.2
```

No ar, quem agenda é o GitHub Actions
([.github/workflows/carga.yml](.github/workflows/carga.yml)): dia 1 de cada
mês, e por botão em **Actions → carga → Run workflow**, onde dá para escolher
os períodos. Cron job no Render é plano pago, e a carga não é serviço
perpétuo: sobe, roda e morre. O mesmo código roda nos três lugares; muda só o
DSN.

Antes do primeiro uso, crie o segredo `TRILHA_DSN` no repositório
(**Settings → Secrets and variables → Actions**) com a connection string
**externa** do banco no papel `trilha_app`. Para montá-la a partir da do
administrador que o provedor mostra:

```
python manutencao/dsn_papel.py "<url externa do admin>" trilha_app "<senha>"
```

A carga é idempotente: cada par conjunto-período é uma transação que apaga e
regrava, com trava contra execução concorrente do mesmo par. Rodar duas vezes
não duplica, e uma falha no meio deixa o banco como estava.

## Cópia de segurança

```
./manutencao/copia_de_seguranca.sh
```

Só `consulta` e `referencia` entram. As oito tabelas de dados públicos são
reconstruíveis: basta rodar a carga de novo. As duas que guardam o uso da
ferramenta não voltam de lugar nenhum, e são pequenas.

## Três sinais dizem se o sistema está bem

```
GET /api/v1/saude
```

```sql
SELECT * FROM carga ORDER BY ano, periodo;
SELECT conjunto, motivo, count(*) FROM rejeicao GROUP BY 1, 2 ORDER BY 3 DESC;
SELECT status_execucao, count(*) FROM consulta GROUP BY 1;
```

O primeiro responde pelo estado da API e dos dois papéis. O segundo é o painel
do ETL: se um período parou de atualizar, ou se a rejeição saltou, a fonte
mudou de formato. O terceiro diz se a tradução feita pelo modelo está piorando.

Rejeição medida na carga completa: 9.574 linhas de 9.083.811 lidas, **0,11%**.
Um salto nesse número é o sinal de alarme.

## Migrações

Os arquivos numerados de `db/` são a linha de base. Mudança de esquema entra
como novo arquivo numerado, aplicado em ordem, nunca por edição de um já
aplicado. O esquema é pequeno e estável, o que dispensa ferramenta de migração.

## O que falta antes de expor na internet

Nada disto está feito, e nenhum é opcional para um sistema público:

1. **TLS.** Resolvido no caminho do Render, que termina TLS na borda e por isso
   permite `TRILHA_COOKIE_SEGURO=1`. Continua faltando no `docker-compose`, que
   serve HTTP puro: ali ainda é preciso um proxy com certificado à frente do
   nginx.
2. **Autenticação real, com perfis.** Hoje o acesso é anônimo e a identidade é
   um identificador de sessão assinado. As telas de coordenação não precisam ser
   públicas, e separá-las exige login.
3. **Limite de taxa na rota de perguntas.** É a única que custa dinheiro por
   chamada, porque é a única que usa o modelo de linguagem. Todas as outras são
   SQL sobre banco próprio.
4. **Limite de tamanho de corpo** nas rotas de escrita.
5. **Registro das consultas rejeitadas**, para enxergar tentativa de abuso. A
   tabela `consulta` já guarda `ERRO_VALIDACAO`; falta a tela que lê isso.
6. **Rotina que fecha consultas presas.** Uma execução interrompida de forma
   abrupta fica em `EM_EXECUCAO` para sempre; uma tarefa de manutenção deve
   fechá-las como `TEMPO_ESGOTADO`.

## O certificado da fonte

`dados.ufrn.br` serve a cadeia **incompleta**: manda só o certificado da folha,
sem o intermediário da RNP que liga `*.ufrn.br` a uma raiz confiável.

```
*.ufrn.br
  └─ RNP ICPEdu GR46 OV TLS CA 2025   ← o servidor não envia
       └─ GlobalSign Root R46          ← está no certifi, não no pacote do Debian
```

O Windows busca sozinho o intermediário que falta; o Linux não. Por isso a
carga funcionava na máquina de desenvolvimento e falhava em contêiner com
`unable to get local issuer certificate`.

A correção é apontar o pacote correto, nunca desligar a verificação. A carga
monta o pacote somando `certifi` ao intermediário guardado em
`etl/certificados/`. O mesmo caminho vale nos dois sistemas operacionais.

**O intermediário expira em 19 de novembro de 2030.** Depois disso a carga
volta a falhar e o arquivo precisa ser trocado. O endereço de onde obtê-lo está
em `etl/certificados/LEIAME.md`.

## Privacidade

O discente aparece apenas pelo código pseudonimizado publicado na fonte, sem
nome e sem matrícula. Nenhuma tela expõe esse código, nem mesmo pseudonimizado,
porque cruzá-lo entre componentes reconstruiria o histórico de uma pessoa. Toda
saída é agregada, incluindo o sinal condicional do alerta de preparo, que lê o
código de um discente em dois componentes e devolve apenas médias de grupo.
