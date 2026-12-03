import { useMemo, useState } from "react";
import { Link } from "react-router-dom";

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

  const { nos, arestas, largura, altura } = useMemo(() => {
    // Um no por codigo, no menor nivel em que aparece. O mesmo componente pode
    // ser alcancado por mais de um caminho, e cada caminho vira uma aresta.
    const porCodigo = new Map<string, Omit<No, "x" | "y">>();
    porCodigo.set(trilha.codigo, {
      codigo: trilha.codigo, nome: nomeAlvo, nivel: 0,
      taxa: null, encerradas: 0, fragil: false,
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
        });
      }
    }

    const ligacoes = new Set<string>();
    for (const item of trilha.itens) {
      if (item.origem) ligacoes.add(`${item.origem}|${item.codigo}`);
    }

    const niveis = [...porCodigo.values()].reduce((maior, n) =>
      Math.max(maior, n.nivel), 0);

    const porNivel = new Map<number, Omit<No, "x" | "y">[]>();
    for (const no of porCodigo.values()) {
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

    const arestasFinais = [...ligacoes]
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
      largura: MARGEM * 2 + (niveis + 1) * PASSO_X - (PASSO_X - LARGURA_NO),
      altura: MARGEM * 2 + alturaMaxima * PASSO_Y - (PASSO_Y - ALTURA_NO),
    };
  }, [trilha, nomeAlvo]);

  const noAtivo = nos.find((no) => no.codigo === ativo);

  return (
    <div className="area-grafico">
      <div className="grafo-rolagem">
        <svg className="grafo" width={largura} height={altura}
             viewBox={`0 0 ${largura} ${altura}`} role="img"
             aria-label={
               `Cadeia de ${trilha.itens.length} componentes a partir de ` +
               `${trilha.codigo}, no sentido ${trilha.sentido}. A lista completa ` +
               "esta na tabela abaixo."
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
            const alvo = no.nivel === 0;
            const preenchido = no.taxa === null ? 0 : (no.taxa / 100) * (LARGURA_NO - 24);
            return (
              <g key={no.codigo}
                 onMouseEnter={() => setAtivo(no.codigo)}
                 onMouseLeave={() => setAtivo(null)}>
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
                    {alvo ? "componente consultado" : "sem matricula na janela"}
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
            {noAtivo.nivel === 0
              ? "componente consultado"
              : noAtivo.taxa === null
                ? "sem matricula encerrada na janela carregada"
                : `retencao de ${noAtivo.taxa}% em ${noAtivo.encerradas} encerradas` +
                  (noAtivo.fragil ? ", amostra insuficiente" : "")}
          </span>
          {noAtivo.nivel > 0 ? (
            <>
              <br />
              <span className="dica-linha">
                <Link to={`/componente/${noAtivo.codigo}`}>abrir este componente</Link>
              </span>
            </>
          ) : null}
        </div>
      ) : null}

      <p className="nota" style={{ marginTop: "var(--r3)" }}>
        A barra em cada no e a taxa de retencao do componente na janela
        carregada. A seta aponta no sentido do tempo: o que vem antes esta a
        esquerda.
      </p>
    </div>
  );
}
