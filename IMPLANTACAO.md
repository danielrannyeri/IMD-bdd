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

## As duas formas de servir o front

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

## Onde hospedar

| Peça | Requisito que não é negociável |
|---|---|
| Banco | Postgres gerenciado **que permita criar papéis próprios**. A separação entre leitura e escrita é parte do desenho, não detalhe de instalação |
| API | Qualquer plataforma que rode contêiner |
| Front | Qualquer hospedagem de estático |
| Carga | Agendador que rode um contêiner até o fim |

Os scripts de `db/` rodam uma vez, na criação. Num Postgres gerenciado, aplique
os arquivos numerados em ordem, na mão, e depois `db/05_senhas.sh` ou um
`ALTER ROLE` equivalente.

## Periodicidade da carga

| Conjunto | Quando | Por quê |
|---|---|---|
| Turmas e Matrículas | semanal no período corrente, uma vez após encerrar | a carga semanal alimenta oferta e concorrência; desempenho só depois do encerramento, por R13 |
| Componentes Curriculares | uma vez por período letivo | dispara a regravação dos pré-requisitos |
| Currículo e Estruturas | anual, conferindo a cada período | o currículo não é versionado, a carga substitui o vínculo vigente |
| Cursos | trimestral | tabela pequena e quase estável |

Exemplo de agendamento, semanal às segundas de madrugada:

```
0 3 * * 1  cd /opt/trilha && docker compose -f docker-compose.prod.yml run --rm carga --periodos 2025.2
```

A carga é idempotente: cada par conjunto-período é uma transação que apaga e
regrava, com trava contra execução concorrente do mesmo par. Rodar duas vezes
não duplica, e uma falha no meio deixa o banco como estava.

## Cópia de segurança

```
./db/copia_de_seguranca.sh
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

1. **TLS.** Um proxy à frente do nginx, com certificado. Hoje a pilha serve HTTP.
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
