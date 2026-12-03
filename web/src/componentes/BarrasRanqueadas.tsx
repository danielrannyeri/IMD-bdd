import { useState } from "react";

/*
  Barras horizontais ranqueadas. Serve a F03 (gargalos do curriculo) e a F14
  (retencao dos pre-requisitos): a pergunta das duas e magnitude por categoria
  com nome comprido, e barra horizontal e a forma que acomoda o nome.

  Serie unica. A cor nao codifica nada, o comprimento carrega a magnitude. Nao
  ha legenda porque nao ha o que distinguir, e nao ha rampa de cor por valor
  porque o valor ja esta no comprimento e no rotulo da ponta.

  A barra tem no maximo 24px, ponta arredondada de 4px e quadrada na linha de
  base, e 2px de respiro entre vizinhas.
*/

export type ItemBarra = {
  chave: string;
  rotulo: string;
  apoio?: string;
  valor: number | null;
  detalhe: string;
  fragil: boolean;
};

const LARGURA = 760;
const ALTURA_FAIXA = 30;
const ESPESSURA = 18;
const ESQUERDA = 188;
const DIREITA = 56;

export function BarrasRanqueadas({
  itens,
  unidade = "%",
  maximo,
}: {
  itens: ItemBarra[];
  unidade?: string;
  maximo?: number;
}) {
  const [ativo, setAtivo] = useState<number | null>(null);

  const teto = maximo ?? Math.max(100, ...itens.map((i) => i.valor ?? 0));
  const altura = itens.length * ALTURA_FAIXA + 26;
  const util = LARGURA - ESQUERDA - DIREITA;

  return (
    <div className="area-grafico">
      <svg className="grafico" viewBox={`0 0 ${LARGURA} ${altura}`} role="img"
           aria-label={
             "Ranqueamento: " +
             itens
               .map((i) => `${i.rotulo}, ${i.valor === null ? "sem dados" : `${i.valor}${unidade}`}`)
               .join("; ")
           }>
        {[0, teto / 2, teto].map((valor) => {
          const x = ESQUERDA + (valor / teto) * util;
          return (
            <g key={valor}>
              <line className="grafico-grade" x1={x} y1={4}
                    x2={x} y2={itens.length * ALTURA_FAIXA + 4} />
              <text className="grafico-tinta" x={x} y={altura - 6} textAnchor="middle">
                {Math.round(valor)}
                {unidade}
              </text>
            </g>
          );
        })}

        {itens.map((item, indice) => {
          // Sem dado e diferente de zero: nao desenha barra, escreve a palavra.
          const semDado = item.valor === null;
          const valor = item.valor ?? 0;
          const comprimento = semDado ? 0 : Math.max(2, (valor / teto) * util);
          // 2px de respiro entre barras vizinhas sai do proprio passo da faixa.
          const y = indice * ALTURA_FAIXA + (ALTURA_FAIXA - ESPESSURA) / 2 + 4;
          return (
            <g key={item.chave}>
              <text className="grafico-tinta" x={ESQUERDA - 10} y={y + ESPESSURA / 2 + 4}
                    textAnchor="end">
                {item.rotulo.length > 26 ? `${item.rotulo.slice(0, 25)}…` : item.rotulo}
              </text>
              {/* Ponta arredondada de 4px, quadrada na linha de base. */}
              {semDado ? null : (
                <path className="grafico-barra"
                      d={pontaArredondada(ESQUERDA, y, comprimento, ESPESSURA, 4)} />
              )}
              <text className={semDado ? "grafico-tinta" : "grafico-rotulo"}
                    x={ESQUERDA + comprimento + 8} y={y + ESPESSURA / 2 + 4}>
                {semDado ? "sem dados" : `${valor}${unidade}`}
              </text>
              <rect className="grafico-alvo" x={0} y={indice * ALTURA_FAIXA + 4}
                    width={LARGURA} height={ALTURA_FAIXA}
                    onMouseEnter={() => setAtivo(indice)}
                    onMouseLeave={() => setAtivo(null)}
                    onFocus={() => setAtivo(indice)}
                    onBlur={() => setAtivo(null)}
                    tabIndex={0}
                    aria-label={
                      semDado
                        ? `${item.rotulo}: sem dados. ${item.detalhe}`
                        : `${item.rotulo}: ${valor}${unidade}. ${item.detalhe}`
                    } />
            </g>
          );
        })}

        <line className="grafico-eixo" x1={ESQUERDA} y1={4}
              x2={ESQUERDA} y2={itens.length * ALTURA_FAIXA + 4} />
      </svg>

      {ativo !== null ? (
        <div className="dica"
             style={{
               left: `${(ESQUERDA / LARGURA) * 100}%`,
               top: `${((ativo * ALTURA_FAIXA + 4) / altura) * 100}%`,
               transform: "translateY(-100%)",
             }}>
          <span className="dica-titulo">{itens[ativo].rotulo}</span>
          {itens[ativo].apoio ? (
            <>
              <span className="dica-linha">{itens[ativo].apoio}</span>
              <br />
            </>
          ) : null}
          <span className="dica-linha">{itens[ativo].detalhe}</span>
          {itens[ativo].fragil ? (
            <>
              <br />
              <span className="dica-linha">amostra insuficiente (R14)</span>
            </>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}

/** Retangulo com as duas quinas da ponta arredondadas e a base quadrada. */
function pontaArredondada(
  x: number, y: number, largura: number, altura: number, raio: number,
) {
  const r = Math.min(raio, largura);
  return [
    `M${x} ${y}`,
    `H${x + largura - r}`,
    `Q${x + largura} ${y} ${x + largura} ${y + r}`,
    `V${y + altura - r}`,
    `Q${x + largura} ${y + altura} ${x + largura - r} ${y + altura}`,
    `H${x}`,
    "Z",
  ].join(" ");
}
