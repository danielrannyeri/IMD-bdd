import { useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";

import type { Trilha } from "../api/cliente";

/*
  A cadeia de pre-requisitos desenhada.

  Ela e lida melhor desenhada do que listada, porque a pergunta do aluno e sobre
  encadeamento: o que vem antes do que, e quantos passos ate chegar la. Uma
  tabela ordenada por nivel responde "em que nivel esta", que nao e a pergunta.

  O fluxo e sempre da esquerda para a direita na ordem do tempo. Em EXIGE o
  componente fica a direita e os pre-requisitos recuam para a esquerda; em
  DESTRAVA ele fica a esquerda e o que depende dele avanca para a direita.

  A dificuldade de cada no entra por comprimento de barra, e nao por cor de
  fundo. Comprimento e leitura mais precisa que matiz, e deixa o texto do no
  usar ficha de texto em vez de ter que mudar de cor conforme o preenchimento.

  Dois pontos que custaram para chegar aqui:

  O no inteiro e clicavel. Antes, o unico caminho para outra materia era um
  link dentro da dica que aparece no hover do no; para alcanca-lo era preciso
  tirar o ponteiro do no, e ai a dica sumia. O link existia e nao dava para
  usar.

  O catalogo da UFRN guarda codigo aposentado. A cadeia de ECT2413, por
  exemplo, tem treze passos que levam a codigos ECT1xxx do curriculo antigo,
  que nao abrem turma desde antes da janela. Eles sao pre-requisito de verdade
  no papel, e por isso nao sao apagados do banco, mas enchem o desenho de caixa
  vazia. O filtro os esconde por padrao e religa as arestas por cima deles: se
  A exige B e B exige C, e B esta escondido, fica A exige C. A cadeia continua
  verdadeira, e o que o aluno ve e so o que ele pode cursar.
*/

const LARGURA_NO = 176;
const ALTURA_NO = 56;
const PASSO_X = 236;
const PASSO_Y = 72;
const MARGEM = 16;

type No = {
  codigo: string;
  nome: string;
  nivel: number;
  taxa: number | null;
  encerradas: number;
  fragil: boolean;
  ultimaOferta: string | null;
  x: number;
  y: number;
};

export function GrafoTrilha({
  trilha,
  nomeAlvo,
}: {
  trilha: Trilha;
  nomeAlvo: string;
}) {
  const [ativo, setAtivo] = useState<string | null>(null);
  const [ocultar, setOcultar] = useState(true);
  const navegar = useNavigate();

  const { nos, arestas, largura, altura, ocultos } = useMemo(() => {
    // Um no por codigo, no menor nivel em que aparece. O mesmo componente pode
    // ser alcancado por mais de um caminho, e cada caminho vira uma aresta.
    const porCodigo = new Map<string, Omit<No, "x" | "y">>();
    porCodigo.set(trilha.codigo, {
      codigo: trilha.codigo, nome: nomeAlvo, nivel: 0,
      taxa: null, encerradas: 0, fragil: false, ultimaOferta: null,
    });

    for (const item of trilha.itens) {
      const atual = porCodigo.get(item.codigo);
      if (!atual || item.nivel < atual.nivel) {
        porCodigo.set(item.codigo, {
          codigo: item.codigo,
          nome: item.nome,
          nivel: item.nivel,
          taxa: item.taxa_retencao ?? null,
          encerradas: item.encerradas ?? 0,
          fragil: item.amostra_insuficiente ?? true,
          ultimaOferta: item.ultima_oferta ?? null,
        });
      }
    }

    const ligacoes = new Set<string>();
    for (const item of trilha.itens) {
      if (item.origem) ligacoes.add(`${item.origem}|${item.codigo}`);
    }

    // Quem fica de fora: nunca abriu turma na janela. O componente consultado
    // nunca e escondido, mesmo sem oferta, porque e o assunto da tela.
    const escondidos = new Set<string>();
    if (ocultar) {
      for (const no of porCodigo.values()) {
        if (no.codigo !== trilha.codigo && no.ultimaOferta === null) {
          escondidos.add(no.codigo);
        }
      }
    }

    const filhos = new Map<string, string[]>();
    for (const chave of ligacoes) {
      const [de, para] = chave.split("|");
      filhos.set(de, [...(filhos.get(de) ?? []), para]);
    }

    // Religacao: a partir de cada no visivel, desce atravessando so escondidos
    // ate encontrar o proximo visivel, e liga direto nele.
    const visiveis = [...porCodigo.values()].filter(
      (no) => !escondidos.has(no.codigo));
    const arestasVisiveis = new Set<string>();
    for (const no of visiveis) {
      const pilha = [...(filhos.get(no.codigo) ?? [])];
      const andados = new Set<string>();
      while (pilha.length > 0) {
        const atual = pilha.pop() as string;
        if (andados.has(atual)) continue;
        andados.add(atual);
        if (escondidos.has(atual)) {
          pilha.push(...(filhos.get(atual) ?? []));
        } else if (atual !== no.codigo && porCodigo.has(atual)) {
          arestasVisiveis.add(`${no.codigo}|${atual}`);
        }
      }
    }

    // Os niveis sao recalculados depois do filtro: esconder uma coluna inteira
    // deixaria um buraco no desenho, e a distancia ate o alvo mudou de fato.
    // Relaxacao limitada pelo numero de nos, que termina mesmo se a fonte
    // publicar um ciclo de pre-requisitos.
    const nivelDe = new Map<string, number>([[trilha.codigo, 0]]);
    const listaArestas = [...arestasVisiveis].map((chave) => chave.split("|"));
    for (let volta = 0; volta < visiveis.length; volta += 1) {
      let mudou = false;
      for (const [de, para] of listaArestas) {
        const base = nivelDe.get(de);
        if (base === undefined) continue;
        if ((nivelDe.get(para) ?? -1) < base + 1) {
          nivelDe.set(para, base + 1);
          mudou = true;
        }
      }
      if (!mudou) break;
    }

    const comNivel = visiveis.map((no) => ({
      ...no, nivel: nivelDe.get(no.codigo) ?? no.nivel,
    }));
    const niveis = comNivel.reduce((maior, n) => Math.max(maior, n.nivel), 0);

    const porNivel = new Map<number, Omit<No, "x" | "y">[]>();
    for (const no of comNivel) {
      const lista = porNivel.get(no.nivel) ?? [];
      lista.push(no);
      porNivel.set(no.nivel, lista);
    }

    const posicionados = new Map<string, No>();
    const alturaMaxima = Math.max(
      ...[...porNivel.values()].map((lista) => lista.length),
    );

    for (const [nivel, lista] of porNivel) {
      lista.sort((a, b) => a.codigo.localeCompare(b.codigo));
      // EXIGE recua: o nivel mais fundo e o mais antigo, e fica mais a esquerda.
      const coluna = trilha.sentido === "EXIGE" ? niveis - nivel : nivel;
      const sobra = (alturaMaxima - lista.length) / 2;
      lista.forEach((no, indice) => {
        posicionados.set(no.codigo, {
          ...no,
          x: MARGEM + coluna * PASSO_X,
          y: MARGEM + (sobra + indice) * PASSO_Y,
        });
      });
    }

    const arestasFinais = [...arestasVisiveis]
      .map((chave) => {
        const [de, para] = chave.split("|");
        const origem = posicionados.get(de);
        const destino = posicionados.get(para);
        if (!origem || !destino) return null;
        // A seta aponta sempre no sentido do tempo, da esquerda para a direita.
        return origem.x <= destino.x
          ? { de: origem, para: destino }
          : { de: destino, para: origem };
      })
      .filter((a): a is { de: No; para: No } => a !== null);

    return {
      nos: [...posicionados.values()],
      arestas: arestasFinais,
      ocultos: escondidos.size,
      largura: MARGEM * 2 + (niveis + 1) * PASSO_X - (PASSO_X - LARGURA_NO),
      altura: MARGEM * 2 + alturaMaxima * PASSO_Y - (PASSO_Y - ALTURA_NO),
    };
  }, [trilha, nomeAlvo, ocultar]);

  const noAtivo = nos.find((no) => no.codigo === ativo);

  // Quantos ficariam escondidos se o filtro estivesse ligado. Precisa ser
  // contado mesmo com o filtro desligado, senao o botao de voltar a esconder
  // nao teria numero para mostrar.
  const semOferta = trilha.itens.filter(
    (item) => item.ultima_oferta == null).length;

  function abrir(codigo: string) {
    if (codigo !== trilha.codigo) navegar(`/componente/${codigo}`);
  }

  return (
    <div className="area-grafico">
      <div className="grafo-rolagem">
        <svg className="grafo" width={largura} height={altura}
             viewBox={`0 0 ${largura} ${altura}`} role="img"
             aria-label={
               `Cadeia de ${nos.length - 1} componentes a partir de ` +
               `${trilha.codigo}, no sentido ${trilha.sentido}. A lista completa ` +
               "está na tabela abaixo."
             }>
          <defs>
            <marker id="ponta" viewBox="0 0 10 10" refX="9" refY="5"
                    markerWidth="6" markerHeight="6" orient="auto-start-reverse">
              <path d="M0 0 10 5 0 10z" fill="var(--eixo)" />
            </marker>
          </defs>

          {arestas.map((aresta) => {
            const x1 = aresta.de.x + LARGURA_NO;
            const y1 = aresta.de.y + ALTURA_NO / 2;
            const x2 = aresta.para.x;
            const y2 = aresta.para.y + ALTURA_NO / 2;
            const meio = (x2 - x1) / 2;
            return (
              <path key={`${aresta.de.codigo}-${aresta.para.codigo}`}
                    className="grafo-aresta"
                    markerEnd="url(#ponta)"
                    d={`M${x1} ${y1} C${x1 + meio} ${y1} ${x2 - meio} ${y2} ${x2} ${y2}`} />
            );
          })}

          {nos.map((no) => {
            const alvo = no.nivel === 0 && no.codigo === trilha.codigo;
            const preenchido = no.taxa === null ? 0 : (no.taxa / 100) * (LARGURA_NO - 24);
            return (
              <g key={no.codigo}
                 className={alvo ? undefined : "grafo-clicavel"}
                 role={alvo ? undefined : "link"}
                 tabIndex={alvo ? undefined : 0}
                 aria-label={alvo ? undefined : `Abrir ${no.codigo}, ${no.nome}`}
                 onMouseEnter={() => setAtivo(no.codigo)}
                 onMouseLeave={() => setAtivo(null)}
                 onFocus={() => setAtivo(no.codigo)}
                 onBlur={() => setAtivo(null)}
                 onClick={() => abrir(no.codigo)}
                 onKeyDown={(evento) => {
                   if (evento.key === "Enter" || evento.key === " ") {
                     evento.preventDefault();
                     abrir(no.codigo);
                   }
                 }}>
                <rect className={alvo ? "grafo-no grafo-no-alvo" : "grafo-no"}
                      x={no.x} y={no.y} width={LARGURA_NO} height={ALTURA_NO}
                      rx={8} />
                <text className="grafo-codigo" x={no.x + 12} y={no.y + 19}>
                  {no.codigo}
                </text>
                <text className="grafo-nome" x={no.x + 12} y={no.y + 33}>
                  {no.nome.length > 24 ? `${no.nome.slice(0, 23)}…` : no.nome}
                </text>
                {no.taxa === null ? (
                  <text className="grafo-nome" x={no.x + 12} y={no.y + 47}>
                    {alvo
                      ? "componente consultado"
                      : no.ultimaOferta === null
                        ? "nunca ofertada na janela"
                        : "sem matrícula encerrada"}
                  </text>
                ) : (
                  <>
                    <rect className="grafo-trilho" x={no.x + 12} y={no.y + 42}
                          width={LARGURA_NO - 24} height={5} rx={2.5} />
                    <rect className="grafo-medida" x={no.x + 12} y={no.y + 42}
                          width={Math.max(2, preenchido)} height={5} rx={2.5} />
                    <text className="grafo-taxa" x={no.x + LARGURA_NO - 12}
                          y={no.y + 19} textAnchor="end">
                      {no.taxa}%
                    </text>
                  </>
                )}
              </g>
            );
          })}
        </svg>
      </div>

      {noAtivo ? (
        <div className="dica"
             style={{ left: 16, top: 12, transform: "none", position: "sticky" }}>
          <span className="dica-titulo">
            {noAtivo.codigo} · {noAtivo.nome}
          </span>
          <span className="dica-linha">
            {noAtivo.codigo === trilha.codigo
              ? "componente consultado"
              : noAtivo.taxa === null
                ? noAtivo.ultimaOferta === null
                  ? "nunca abriu turma na janela carregada"
                  : `ofertada até ${noAtivo.ultimaOferta}, sem matrícula encerrada`
                : `retenção de ${noAtivo.taxa}% em ${noAtivo.encerradas} encerradas` +
                  (noAtivo.fragil ? ", amostra insuficiente" : "")}
          </span>
          {noAtivo.codigo !== trilha.codigo ? (
            <>
              <br />
              <span className="dica-linha">clique para abrir esta matéria</span>
            </>
          ) : null}
        </div>
      ) : null}

      <p className="nota" style={{ marginTop: "var(--r3)" }}>
        A barra em cada nó é a taxa de retenção do componente na janela
        carregada. A seta aponta no sentido do tempo: o que vem antes está à
        esquerda. Clique num nó para abrir a matéria.
      </p>

      {semOferta > 0 ? (
        <p className="nota">
          {ocultar
            ? `${ocultos} ${ocultos === 1 ? "matéria aposentada está oculta" :
                "matérias aposentadas estão ocultas"}: ` +
              "não abrem turma na janela carregada, e as setas foram religadas " +
              "por cima delas. "
            : "Mostrando também as matérias que não abrem turma na janela " +
              "carregada, que costumam ser códigos de currículo antigo. "}
          <button type="button" className="elo-nota"
                  onClick={() => setOcultar((valor) => !valor)}>
            {ocultar ? "mostrar todas" : `ocultar as ${semOferta} sem oferta`}
          </button>
        </p>
      ) : null}
    </div>
  );
}
